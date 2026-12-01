#!/bin/sh
# Stabla u C# + ASD — statika u _site/ (Vercel buildCommand: "sh build.sh")
set -e
mkdir -p _site
cp index.html stabla.html styles.css app.js data-graph.js data-lessons.js data-quizzes.js \
   favicon.svg hub-favicon.svg asd.html asd.js asd-favicon.svg \
   data-asd-graph.js data-asd-lessons.js data-asd-quizzes.js gamification.js \
   _site/
cp -r fig _site/fig
