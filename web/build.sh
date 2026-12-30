#!/bin/sh
# Puts the site in a folder: sh web/build.sh public
set -e
mkdir -p "$1"
cp web/index.html web/site.css web/site.js web/work.js web/worker.js web/exemples.js web/english.js web/english.json web/logo.svg web/logo.png web/partage.png \
   web/archivo.woff2 web/archivo-LICENSE.txt "$1"
cp -r web/vues geochem/published.npz "$1"
tar czf "$1/app.tar.gz" --exclude=__pycache__ --exclude=geochem/published.npz web/studio.py web/analyses.py web/dilution.py web/compiled.py web/english.py web/english.json geochem \
    examples/published examples/zircon_alaska.py examples/usgs_yukon_tanana
