# High-Level Architecture — `click` (`8.5.1` / `cf19179e8e2f`)

> Grounded in `17` parsed source modules under `C:\Users\Niranjan\Downloads\niran code evaluater\NIRAN-TASKFORGE-AI\workspace\click`.

```mermaid
flowchart TB
    subgraph PublicAPI["Public Entry & Decorators"]
        mod_click["click (src/click/__init__.py)"]
        mod_click_decorators["click.decorators (src/click/decorators.py)"]
        mod_click_exceptions["click.exceptions (src/click/exceptions.py)"]
        mod_click_globals["click.globals (src/click/globals.py)"]
    end
    subgraph CoreEngine["Core Execution & Parameter Resolution"]
        mod_click_core(("click.core (src/click/core.py)"))
        mod_click_parser(("click.parser (src/click/parser.py)"))
        mod_click_types(("click.types (src/click/types.py)"))
    end
    subgraph SupportIO["Formatting, Terminal UI, Completion & Testing"]
        mod_click__compat["click._compat (src/click/_compat.py)"]
        mod_click__termui_impl["click._termui_impl (src/click/_termui_impl.py)"]
        mod_click__textwrap["click._textwrap (src/click/_textwrap.py)"]
        mod_click__utils["click._utils (src/click/_utils.py)"]
        mod_click__winconsole["click._winconsole (src/click/_winconsole.py)"]
        mod_click_formatting["click.formatting (src/click/formatting.py)"]
        mod_click_shell_completion["click.shell_completion (src/click/shell_completion.py)"]
        mod_click_termui["click.termui (src/click/termui.py)"]
        mod_click_testing["click.testing (src/click/testing.py)"]
        mod_click_utils["click.utils (src/click/utils.py)"]
    end
    mod_click__compat --> mod_click__winconsole
    mod_click__termui_impl --> mod_click__compat
    mod_click__termui_impl --> mod_click_exceptions
    mod_click__termui_impl --> mod_click_utils
    mod_click__textwrap --> mod_click__compat
    mod_click__winconsole --> mod_click__compat
    mod_click_core --> mod_click
    mod_click_core --> mod_click__utils
    mod_click_core --> mod_click_decorators
    mod_click_core --> mod_click_exceptions
    mod_click_core --> mod_click_formatting
    mod_click_core --> mod_click_globals
    mod_click_core --> mod_click_parser
    mod_click_core --> mod_click_shell_completion
    mod_click_core --> mod_click_termui
    mod_click_core --> mod_click_types
    mod_click_core --> mod_click_utils
    mod_click_decorators --> mod_click_core
    mod_click_decorators --> mod_click_globals
    mod_click_decorators --> mod_click_utils
    mod_click_exceptions --> mod_click__compat
    mod_click_exceptions --> mod_click_globals
    mod_click_exceptions --> mod_click_utils
    mod_click_formatting --> mod_click__compat
    mod_click_formatting --> mod_click__textwrap
    mod_click_formatting --> mod_click_parser
    mod_click_parser --> mod_click__utils
    mod_click_parser --> mod_click_exceptions
    mod_click_parser --> mod_click_shell_completion
    mod_click_shell_completion --> mod_click_core
    mod_click_shell_completion --> mod_click_utils
    mod_click_termui --> mod_click
    mod_click_termui --> mod_click__compat
    mod_click_termui --> mod_click__termui_impl
    mod_click_termui --> mod_click_exceptions
    mod_click_termui --> mod_click_globals
    mod_click_termui --> mod_click_types
    mod_click_termui --> mod_click_utils
    mod_click_testing --> mod_click
    mod_click_testing --> mod_click__compat
    mod_click_testing --> mod_click_formatting
    mod_click_testing --> mod_click_termui
    mod_click_testing --> mod_click_utils
    mod_click_types --> mod_click__compat
    mod_click_types --> mod_click_exceptions
    mod_click_types --> mod_click_shell_completion
    mod_click_types --> mod_click_utils
    mod_click_utils --> mod_click__compat
    mod_click_utils --> mod_click_exceptions
    mod_click_utils --> mod_click_globals
```
