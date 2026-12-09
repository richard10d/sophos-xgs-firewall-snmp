# Social preview image

Copyright (c) 2026 Richard Roderick (10D Tech). Released under the MIT License.

`social-preview.html` is the design for `docs/images/social-preview.png`, the 1280×640 image
GitHub shows when the repository is linked elsewhere (Settings → General → Social preview).
To regenerate the PNG after editing the HTML, render it at exactly 1280×640 with a device
scale factor of 1, for example with Playwright:

```js
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1280, height: 640 }, deviceScaleFactor: 1 });
  await p.goto('file://' + require('path').resolve('build/social/social-preview.html'));
  await p.screenshot({ path: 'docs/images/social-preview.png' });
  await b.close();
})();
```

Then upload the PNG under Settings → General → Social preview. Keep it under 1 MB.
