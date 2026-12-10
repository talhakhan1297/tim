# tim

a very minimal terminal text editor written in Python. Open a file with `tim filename.py` to view and edit it in a clean, distraction-free screen that shows only the file content and a command field at the bottom.

## features

- [x] parse an existing file with `tim` command and throw error if the file doesn't exist
- [x] add installation steps in README.md
- [x] restore the terminal on exit or crash (ctrl+c cmd)
- [x] rander a clean text editor view (it will have only the file content and a bottom command field)
- [x] handle window resizing and line wraping
- [x] handle arrow key inputs
- [x] add cursor and move it with arrow keys
- [x] scroll vert/hort when cursor goes out of bound and window resizing and keeping cursor line in view
- [ ] command mode (`Esc`) and commands: `:w` save, `:q` quit, `:wq` save and quit (command mode will be default)
- [ ] insert mode (`i`), insert and delete text, split and join lines (maintain cursor and scroll)
- [ ] undo and redo
