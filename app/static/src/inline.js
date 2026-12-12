// Inlines compiled CSS + app.js into template.html. Called by ../build.sh.
const fs = require("fs");
const [tpl, js, css, out] = process.argv.slice(2);
let html = fs.readFileSync(tpl, "utf8");
const jsSrc = fs.readFileSync(js, "utf8");
const cssSrc = fs.readFileSync(css, "utf8");
if (/<\/script/i.test(jsSrc)) throw new Error("app.js must not contain </script");
if (/<\/style/i.test(cssSrc)) throw new Error("CSS must not contain </style");
for (const m of ["/*__TAILWIND_CSS__*/", "/*__APP_JS__*/"]) if (!html.includes(m)) throw new Error("template marker missing: " + m);
// use function replacers so `$` sequences in the sources are kept literally
html = html.replace("/*__TAILWIND_CSS__*/", () => cssSrc).replace("/*__APP_JS__*/", () => jsSrc);
fs.writeFileSync(out, html);
