# The graphics

`SPOOGE/docs/pictures.md` takes one picture through all the steps, and `gfx/README.md` in the project is the reference. This page is about how to do it for a whole game, and how to make the pictures good.

## What is in git

The mask is your picture XOR the original's. It has nothing that anybody can see without the original. The finished PNG has the original's shapes, so git ignores `art/`. Masks and palettes go in git.

So there are two kinds of picture:

- **A picture over the original's**: everything that the original has as a bitmap. It has a mask.
- **A picture that is all yours**: where the original has no bitmap to be masked, such as a scene that it draws with lines and fills. It is data of your own (`SPOOGE/docs/own-data.md`), goes in git, and is drawn from nothing. UrbanUpstart's places are like this, and `tools/art/README.md` there has their design.

## When the table cannot describe a picture

Packed pictures, and masks in an unusual order, cannot be in `gfx/pictures.json`. Keep the same rule with your own code: the game brings the original's picture to one plain form in RAM, then XORs your mask over it. A tool in `tools/` makes the same plain form on your computer and writes the mask, stored with your own data. Never store the finished picture: it has the original's shape.

## Plan the colours first

One palette has 256 indexes. Divide them before you draw, because a picture's indexes are in its mask.

- **A common set** for what is in every scene: player, panel, fonts, effects.
- **A set for each scene or level**. They all have the same indexes, and only one is loaded. ChaseHQ has 128 common indexes and then 96 that every stage gives its own colours.
- **A range for the program**: sky, bars, lights, colours that change. No picture uses it. ChaseHQ keeps 32.
- **A palette of its own, all 256 indexes,** for a full screen that is alone: title, loading screen, ending.

Index 227 is transparent in every picture. Layer 2 also hides any index that has the colour 0xE3 (magenta), so give that colour to no other index.

A Next colour has 3 bits each for red, green and blue. Choose colours from those levels. Make ramps from dark to light for each material, some 4 to 8 steps, and give each ramp indexes in a row.

## Keep the original's shape

The player must know every picture at once.

- For a masked picture, keep the outline exactly: a pixel is transparent where the original shows what is behind it. `tools/masks.py png` gives you that as index 227.
- A plain picture has no outline in the data. Its paper is background, detail or light, and only the use of the picture says which. Look at it in the game, then make the background index 227 and paint the rest.
- Keep every line and mark that says what a thing is: windows, wheels, eyes, letters, insignia.
- Keep the size, the ground line and the centre, so that collisions still look right.
- Frames of one thing have the same colours in the same places. So do its smaller sizes.
- Take the colour of a thing from the original's attributes, the box and the text of the game, and then from what the thing is in life.

## Paint it

The black and white PNG is a drawing of dark lines and flat areas. Paint in the pixels, one whole pixel at a time.

- Make programs that paint, not one-off edits, so that you can correct a colour and make all of a group again. They read the original's pixels from `original/`. A program with no shapes of the original in it can go in git, in `tools/art/`. Use Pillow, and keep the PNG an 8-bit palette PNG.
- Divide each picture into regions first: body, glass, tyre, skin, sky. Then give each region a ramp.
- One light for the whole scene. A surface facing it is a step or more lighter, and one facing away is darker, with a clear edge between steps.
- Draw texture on purpose: bricks, leaves, seams. Use no blur, no noise, no dither and no conversion from a true-colour image. They look dirty at this size.
- Small sizes need fewer colours and more contrast. Paint them by themselves. A small copy of the large one turns to mud.
- A picture that will be a sprite tile costs half the pattern RAM when it has at most 15 colours and the transparent one ([screen.md](screen.md)).

Backgrounds: a repeated tile must join with its neighbours on each side that it can have. A background keeps lower contrast than what moves over it. A scrolling background must join with itself at the wrap.

Fonts: colour a letter by rows, the same for every letter. It stays readable, and the letters match.

For each group:

```
tools/masks.py png GROUP
# paint art/GROUP/*.png
tools/masks.py palette SET art/GROUP/ONE.png
tools/masks.py make GROUP
tools/masks.py check GROUP
```

`palette` takes the colours of one PNG for the whole set. So every PNG of a set must have the same palette, and it is best to keep that palette in one file that your programs read.

## Look at it

Make a sheet for each group, in `build/`: the original beside yours, 4 or more times larger with no smoothing, on the colours that are behind it in the game. Look for a thing that is not itself any more, single pixels that belong to nothing, two frames that do not agree, and something that disappears against its background. Then look at one real scene of the game. Correct, and look again.
