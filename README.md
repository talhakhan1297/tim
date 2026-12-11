# tim

A very minimal terminal text editor written in Python. Built for learning purposes.

The screen shows only the file's contents and, at the bottom, a one-line command field.

## Requirements

- Python 3.10 or newer
- Linux or macOS, with Bash

## Setup

Run this once from the project root to make the launcher executable:

```bash
chmod +x tim
```

## Opening a file

Run tim from the project root and give it the file to open:

```bash
./tim notes.txt
```

The file must already exist. tim won't open a file that:

- doesn't exist, or is a folder,
- isn't UTF-8 text,
- contains tabs, wide characters (such as emoji or Chinese, Japanese or Korean characters), control characters, or other characters that don't take exactly one column on screen.

If you run `./tim` without a file name, tim prints how to use it and exits.

## Modes

tim has two modes:

- **COMMAND mode**: this is the mode tim starts in. The cursor sits in the command field at the bottom, and whatever you type goes there.
- **INSERT mode**: you move around the file and edit it. The bottom row shows `-- INSERT --`.

| Key   | Does                                          |
| ----- | --------------------------------------------- |
| `i`   | Switch to INSERT mode, from COMMAND mode      |
| `Esc` | Switch back to COMMAND mode, from INSERT mode |

## Editing (INSERT mode)

| Key           | Does                                                                                           |
| ------------- | ---------------------------------------------------------------------------------------------- |
| Arrow keys    | Move the cursor                                                                                |
| Any character | Insert it at the cursor                                                                        |
| `Enter`       | Split the line at the cursor                                                                   |
| `Backspace`   | Delete the character before the cursor; at the start of a line, join it onto the previous line |
| `Tab`         | Insert 4 spaces                                                                                |

Long lines wrap to the width of the window. The view scrolls to keep the cursor's line on screen, including after you resize the window. Characters that tim can't display, such as emoji, are ignored when you type them.

## Saving and quitting (COMMAND mode)

Type a command and press `Enter`:

| Command | Does                |
| ------- | ------------------- |
| `:w`    | Save                |
| `:q`    | Quit without saving |
| `:wq`   | Save and quit       |

`Ctrl+C` quits without saving, from either mode.

While typing a command, `Left`, `Right` and `Backspace` let you fix typos. Any other text does nothing when you press `Enter`; it only clears the command field.

## Example

```text
./tim notes.txt     open the file (starts in COMMAND mode)
i                   switch to INSERT mode
...type...          edit the text
Esc                 back to COMMAND mode
:wq  Enter          save and quit
```

## Running the tests

Run this once from the project root to make the tests executable:

```bash
chmod +x tests.sh
```

From the project root:

```bash
./tests.sh
```
