# tim architecture

tim follows the bloc/cubit pattern: domains do one job each and know nothing about app state; a cubit in presentation owns the one state, listens to the inputs stream, asks domains for new values and emits a new state; a view renders that state.

## Rules

- **Domains** (`src/domain/`) hold no app state. They are classes of static functions that take values, return new values and raise errors. Only `Terminal` keeps internal state (the saved terminal settings and the resize flag), because it can't come from anywhere else.
- **Presentation** (`src/presentation/`) holds the state (`EditorState`), the only thing that changes it (`EditorCubit`), and the view that draws it (`EditorView`).
- **Errors** are raised in domains and caught in presentation: startup errors in `App.run` (printed as `[ERROR] ...`, then exit), a failed save in `EditorCubit` (shown in the bottom Row).
- **`main.py` only delegates** to `App().run()`.
- **Each domain folder's `__init__.py` re-exports its public names**: import `from domain.files import Files`, not from the inner module.
- **Docstrings**: none on simple functions; one line only on complicated ones.

## Structure

```
src/
  main.py
    - main()                                   # App().run()

  domain/
    args/args.py
      - class UsageError(Exception)            # no path given on the command line
      - Args.path() -> str                     # the path from sys.argv

    support/support.py
      - class UnsupportedFile(Exception)       # "File has unsupported characters"
      - Support.is_char_supported(char) -> bool       # takes exactly one column (no tab, wide, control, zero-width, unknown-width)
      - Support.is_file_supported(lines) -> None      # raises UnsupportedFile

    files/files.py
      - class RefusedFile(Exception)           # missing, not a file, not UTF-8, unsupported characters
      - class SaveFailed(Exception)            # e.g. "Permission denied"
      - Files.load(path) -> list[str]          # the Lines; checks them with Support
      - Files.save(path, lines) -> None        # Lines joined by "\n", no final newline
      - Files._read_text(path) -> str          # UTF-8, keeps a lone "\r"
      - Files._split_lines(contents) -> list[str]     # "\n"/"\r\n" endings; [""] for an empty file

    terminal/terminal.py
      - with Terminal(fd=None, out=None)       # raw mode + alternate screen + resize handler; always restored
      - Terminal.read_bytes() -> bytes         # waits up to 50ms; b"" if nothing arrived
      - Terminal.was_resized() -> bool         # true once after each resize
      - Terminal.size() -> (cols, rows)
      - Terminal.write(frame)                  # write and flush
      - Terminal._restore()                    # used by __exit__ and by a half-failed __enter__
      - Terminal._on_resize(signal, frame)     # SIGWINCH: sets the resize flag

    inputs/keys.py
      - ArrowKey, Resized(cols, rows), Key, Input, ESC, ENTER, BACKSPACE, TAB, CTRL_C
    inputs/inputs.py
      - Inputs(terminal).stream() -> Iterator[Input]  # forever: Resized on resize, then the valid Keys of each read (a split escape sequence is held for the next one)
      - _keys(text) -> list[Key]               # arrows, special keys, supported characters; everything else dropped

    text/text.py
      - Position(line, col)                    # frozen; col may be one past the Line's end
      - Text.insert(lines, pos, chars) -> (lines, pos)
      - Text.split_line(lines, pos) -> (lines, pos)
      - Text.delete_before(lines, pos) -> (lines, pos)   # or join with the previous Line at col 0
      - Text.wrap(lines, width) -> list[str]   # every Line wrapped into Rows
      - Text.wrap_line(line, width) -> list[str]
      - Text.line_rows(lines, line, width) -> (first, last)   # Rows that one Line takes

    cursor/cursor.py
      - Cursor.up/down/left/right(lines, pos) -> Position
      - Cursor.screen_position(lines, pos, width) -> (row, col)   # among all wrapped Rows, 0-based
      - Cursor.scroll(lines, pos, scroll, width, height) -> int   # closest Scroll keeping the Cursor's Line in view

  presentation/
    app.py
      - App.run()                              # load the file (or print the error and exit), then run the editor in the terminal

    editor/editor_state.py
      - Mode                                   # COMMAND, INSERT
      - EditorState                            # frozen: path, lines, cursor, mode, command, command_cursor, scroll, size, message, should_quit
      - EditorState.text_size -> (width, height) | None   # None if the terminal is too small to draw on

    editor/editor_cubit.py
      - EditorCubit(state, inputs, files, on_change)
      - start()                                # listen to inputs.stream() until should_quit
      - emit(state)                            # apply the scroll; store and render only if changed
      - _on_input(input)                       # Ctrl+C, Resized, else by mode (clears any message)
      - _on_insert_key / _on_command_key(state, key) -> EditorState
      - _type, _insert_tab, _split_line, _delete_before, _move, _switch_to_command_mode
      - _switch_to_insert_mode, _type_command, _delete_before_command, _move_command_cursor
      - _run_command(state)                    # :w, :q, :wq; anything else only clears the Command field
      - _with_scroll(state)                    # Cursor.scroll for the state's size

    editor/editor_view.py
      - EditorView(terminal).render(state)     # terminal.write(frame(state))
      - frame(state) -> str                    # whole screen, or just a clear if too small
      - _text_rows(state)                      # wrapped Rows from the Scroll
      - _bottom_row(state)                     # message, "-- INSERT --", or the Command field
      - _terminal_cursor(state)                # on the Command cursor or on the Cursor
```

Every cubit handler takes the state and returns a new one; `_on_input` emits once per Input. The Command field is edited as a single Line with `Text` and `Cursor`.

## Who depends on whom

```
main → App → Args, Files, Terminal, Inputs, EditorCubit, EditorState, EditorView
EditorCubit → Text, Cursor, Files (injected), Inputs (injected)
EditorView → Text, Cursor, Terminal (injected)
Files → Support          Inputs → Support, Terminal (injected)          Cursor → Text
```

Domains never import presentation.

## One key press

1. `Terminal.read_bytes()` returns the bytes.
2. `Inputs.stream()` decodes them and keeps only valid Keys, then yields `"a"`.
3. `EditorCubit._on_input("a")` (INSERT mode) calls `Text.insert(...)`.
4. `emit(...)` applies `Cursor.scroll(...)`, stores the state, and calls `view.render(state)`.
5. `frame(state)` is written to the terminal.

## Tests

`tests/test_domain/` covers each domain with plain values (and a real pty for `Terminal`). `tests/test_presentation/` drives the cubit with fake inputs and files, and checks `frame(state)` output. `tests/test_cli.py` runs tim end to end in a pseudo-terminal. Run everything with `./tests.sh`.
