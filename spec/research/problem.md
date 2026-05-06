# Problem Statement

Given sprite sheets like this, how would you make a program or script that will
slice the single image into individual images, each with one expression? The
challenges here are:

- I don't have the coordinates for each image, but I'm happy to give the number
  of columns and rows if it cannot be detected.

- In this case, there are labels under each emoji, so if possible, auto-detect
  those. In cases where it cannot be auto-detected, I'm happy to amend the
  names or similar.

- Remove the background (in this case, black, but could be white or other
  colors) in order to make each emoji have a transparent background.

I'm mostly looking for how you might break down the problem, rather than
looking for a script. This could also be broken down into multiple scripts,
e.g., auto-detection and splitting if it makes it easier.
