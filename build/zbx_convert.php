<?php
// Copyright (c) 2026 Richard Roderick (10D Tech)
// SPDX-License-Identifier: MIT
// Runs a Zabbix front end's own import validation and conversion on a template,
// outside a web server. Usage:
//   php zbx_convert.php <zabbix ui dir> convert <in.json> <out.json>
//     validate strictly, convert up to this Zabbix version's format (as the import API does)
//   php zbx_convert.php <zabbix ui dir> check <in.json>
//     strict validation as a native file of this version, then the import API's
//     constant, default and normalize passes; prints counts

[$self, $ui, $mode, $in] = array_slice($argv, 0, 4);
$out = $argv[4] ?? null;

require $ui.'/include/defines.inc.php';
require $ui.'/include/func.inc.php';
if (!function_exists('_')) {
	function _($s) { return $s; }
}
foreach (['_s', '_n', '_x', '_xs'] as $f) {
	if (!function_exists($f)) {
		eval("function $f(\$s, ...\$a) { return is_string(\$s) && \$a ? @vsprintf(\$s, array_filter(\$a, 'is_scalar')) : \$s; }");
	}
}

$map = [];
$it = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($ui.'/include/classes'));
foreach ($it as $f) {
	if (substr($f->getFilename(), -4) === '.php') {
		$map[substr($f->getFilename(), 0, -4)] = $f->getPathname();
	}
}
spl_autoload_register(function ($c) use ($map) {
	$c = ltrim(strrchr('\\'.$c, '\\'), '\\');
	if (isset($map[$c])) {
		require_once $map[$c];
	}
});

$raw = (new CJsonImportReader())->read(file_get_contents($in));
$vf = new CImportValidatorFactory(CImportReaderFactory::JSON);
$vclass = class_exists('CImportValidator') ? 'CImportValidator' : 'CXmlValidator';
$validator = new $vclass($vf, CImportReaderFactory::JSON);

try {
	$data = $validator->setStrict(true)->validate($raw, '/');

	if ($mode === 'convert') {
		$cf = new CImportConverterFactory();
		foreach ($cf::getSequentialVersions() as $v) {
			if ($data['zabbix_export']['version'] !== $v) {
				continue;
			}
			$data = $cf->getObject($v)->convert($data);
			$data = $validator->setStrict(false)->validate($data, '/');
		}
		// Order keys as this version's schema lists them, as a Zabbix export would.
		$order = static function ($d, $rule) use (&$order) {
			if (!is_array($d) || ($rule['type'] & XML_MULTIPLE) || !isset($rule['rules'])) {
				return $d;
			}
			if ($rule['type'] & XML_INDEXED_ARRAY) {
				$sub = $rule['rules'][$rule['prefix']];
				return array_map(static fn($v) => $order($v, $sub), $d);
			}
			$o = [];
			foreach ($rule['rules'] as $k => $sub) {
				if (array_key_exists($k, $d)) {
					$o[$k] = $order($d[$k], $sub);
				}
			}
			return $o + $d;
		};
		$schema = $vf->getObject(ZABBIX_EXPORT_VERSION)->getSchema();
		$data['zabbix_export'] = $order($data['zabbix_export'], $schema);
		file_put_contents($out, json_encode($data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE));
		echo "converted to ".$data['zabbix_export']['version'].", export version of this tree is ".ZABBIX_EXPORT_VERSION."\n";
	}
	else {
		if ($data['zabbix_export']['version'] !== ZABBIX_EXPORT_VERSION) {
			throw new Exception('file version '.$data['zabbix_export']['version'].' is not native '.ZABBIX_EXPORT_VERSION);
		}
		// Calculated item formulas: the import validation above checks structure only, so run each
		// formula through the same parser and validator the item API uses.
		$formulas = [];
		$collect = static function ($o) use (&$collect, &$formulas) {
			if (!is_array($o)) {
				return;
			}
			if (($o['type'] ?? null) === 'CALCULATED' && isset($o['key'], $o['params'])) {
				$formulas[$o['key']] = $o['params'];
			}
			foreach ($o as $v) {
				$collect($v);
			}
		};
		$collect($data['zabbix_export']['templates']);
		foreach ($formulas as $key => $formula) {
			$error = '';
			if (!CApiInputValidator::validate(['type' => API_CALC_FORMULA, 'flags' => API_ALLOW_LLD_MACRO],
					$formula, '/'.$key, $error)) {
				throw new Exception('formula of '.$key.': '.$error);
			}
		}
		$nformulas = count($formulas);

		// Trigger and trigger prototype expressions, with the parser and validator the trigger API uses.
		$expressions = [];
		$collect_t = static function ($o) use (&$collect_t, &$expressions) {
			if (!is_array($o)) {
				return;
			}
			foreach (['triggers', 'trigger_prototypes'] as $k) {
				foreach ($o[$k] ?? [] as $t) {
					$expressions[$t['name']] = $t['expression'];
					if (($t['recovery_expression'] ?? '') !== '') {
						$expressions[$t['name'].' (recovery)'] = $t['recovery_expression'];
					}
				}
			}
			foreach ($o as $v) {
				$collect_t($v);
			}
		};
		$collect_t($data['zabbix_export']);
		foreach ($expressions as $name => $expression) {
			$parser = new CExpressionParser(['usermacros' => true, 'lldmacros' => true]);
			if ($parser->parse($expression) != CParser::PARSE_SUCCESS) {
				throw new Exception('trigger "'.$name.'": '.$parser->getError());
			}
			$validator = new CExpressionValidator(['usermacros' => true, 'lldmacros' => true]);
			if (!$validator->validate($parser->getResult()->getTokens())) {
				throw new Exception('trigger "'.$name.'": '.$validator->getError());
			}
		}
		$ntriggers = count($expressions);

		$schema = $vf->getObject(ZABBIX_EXPORT_VERSION)->getSchema();
		$data = (new CConstantImportConverter($schema))->convert($data);
		$data = (new CDefaultImportConverter($schema))->convert($data);
		$data = (new CImportDataNormalizer($schema))->normalize($data);
		$data = $data['zabbix_export'] ?? $data;

		// 7.0+: run every preprocessing step through the item API's own parameter rules, which are
		// stricter than the import schema (e.g. "In range" needs max > min).
		$nsteps = 0;
		if (defined('API_PREPROC_PARAMS')) {
			$check_steps = static function ($o, $where) use (&$check_steps, &$nsteps) {
				if (!is_array($o)) {
					return;
				}
				foreach ($o['preprocessing'] ?? [] as $i => $step) {
					$params = $step['parameters'] ?? $step['params'] ?? [];
					if ($params === [] || $params === '') {
						continue;
					}
					$value = is_array($params) ? implode("\n", $params) : $params;
					$rule = ['type' => API_PREPROC_PARAMS, 'flags' => API_ALLOW_USER_MACRO | API_ALLOW_LLD_MACRO,
						'preproc_type' => ['value' => $step['type']]];
					$error = '';
					if (!CApiInputValidator::validate($rule, $value, $where.'/preprocessing/'.($i + 1), $error)) {
						throw new Exception(($o['key'] ?? $o['name'] ?? '?').': '.$error);
					}
					$nsteps++;
				}
				foreach ($o as $k => $v) {
					if ($k !== 'preprocessing' && is_array($v)) {
						$check_steps($v, $where);
					}
				}
			};
			$check_steps($data, '');
		}
		$t = reset($data['templates']);
		$n = static fn($a) => is_array($a) ? count($a) : 0;
		$rules = $t['discovery_rules'] ?? [];
		$protos = array_sum(array_map(static fn($r) => $n($r['item_prototypes'] ?? []), $rules));
		echo "OK native ".ZABBIX_EXPORT_VERSION.": template '".$t['template']."', items ".$n($t['items'] ?? [])
			.", discovery rules ".$n($rules).", item prototypes $protos, macros ".$n($t['macros'] ?? [])
			.", triggers ".$n($data['triggers'] ?? []).", $nformulas formulas and $ntriggers trigger expressions valid"
			.(defined('API_PREPROC_PARAMS') ? ", $nsteps preprocessing steps pass the item API rules" : "")."\n";
	}
}
catch (Throwable $e) {
	fwrite(STDERR, 'FAILED: '.$e->getMessage()."\n");
	exit(1);
}
