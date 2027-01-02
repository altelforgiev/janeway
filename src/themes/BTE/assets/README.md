The files in this directory can be edited and built into Janeway by using gulp.

There is a management command that will build these assets if required in Development.

From the Janeway /src/ directory execute:

python3 manage.py build_assets

Files are output to /src/static/

## BTE: committed compiled stylesheet (important)

The BTE theme is self-contained: its compiled stylesheet is **committed** at
`src/themes/BTE/static/BTE/css/app.css` (byte-identical to the former generated
`src/static/OLH/css/app.css`, sha256 bb117a62...f830c) and the BTE templates
(`core/base.html`, `500.html`) link `{% static "BTE/css/app.css" %}`.
A fresh `git checkout` therefore renders correctly without `build_assets`;
on a server only `collectstatic` (never `--clear`) is needed to publish it as
`/static/BTE/css/app.css`.

`build_assets` still writes `src/static/OLH/css/app.css` and `js/app*.js` (git-ignored).
BTE does not use those files any more, so running it cannot change how BTE looks.
If the BTE styles must change, edit/replace `static/BTE/css/app.css` and commit it.
