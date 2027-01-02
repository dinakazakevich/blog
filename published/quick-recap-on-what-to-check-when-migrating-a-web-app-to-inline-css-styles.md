---
title: "Migrating a web app to inline CSS: a QA checklist"
date: 2018-09-26T00:00:00
description: "What to check after moving a web app to inline CSS, from the page source to visual changes and loading speed."
---

There are many pros and cons of migrating your app to inline CSS styles, but if you’ve decided to migrate entirely to inline styles, here is what you need to check to verify the migration was successful and your styles work as expected.

1. This publication helped me ramp up on inline CSS in no time: <https://varvy.com/pagespeed/inline-small-css.html>
2. Check the page source and verify the style properties inside the `<style>` tag in the `<head>`
3. Verify there are no calls to .css in the page source by searching it for “.css”
4. It’s OK if there are references to a CSS font API, e.g. the Google Fonts API: <https://fonts.googleapis.com/css?family=Open+Sans:400,600>
5. Compare the app before and after the migration for any visual issues in the UI
6. Verify that loading speed improved after the migration, i.e. the app doesn’t load more slowly because the .css file is no longer cached
7. Consider using network throttling to verify app performance (I used the option in Chrome DevTools, as I haven’t mastered anything else yet)

**Tools to check that inline CSS styles work properly:**

- Lighthouse in Chrome DevTools (right-click the app > Inspect > Audits)
- CSS delivery tool: <https://varvy.com/tools/css-delivery/>

Are you an experienced tester? Did I miss anything? Feedback appreciated.

**Happy testing!**
