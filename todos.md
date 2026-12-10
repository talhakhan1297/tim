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
- [ ] scroll vert/hort when cursor goes out of bound
- [ ] command mode (`Esc`) and Insert mode (`i`) (command mode will be default)
- [ ] commands: `:w` save, `:q` quit, `:wq` save and quit
- [ ] insert and delete text, split and join lines
- [ ] undo and redo
