```mermaid
flowchart TD
    mod_click["click"]
    mod_click__compat["click._compat"]
    mod_click__termui_impl["click._termui_impl"]
    mod_click__textwrap["click._textwrap"]
    mod_click__utils["click._utils"]
    mod_click__winconsole["click._winconsole"]
    mod_click_core(("click.core"))
    mod_click_decorators(("click.decorators"))
    mod_click_exceptions["click.exceptions"]
    mod_click_formatting["click.formatting"]
    mod_click_globals["click.globals"]
    mod_click_parser["click.parser"]
    mod_click_shell_completion["click.shell_completion"]
    mod_click_termui["click.termui"]
    mod_click_testing(("click.testing"))
    mod_click_types["click.types"]
    mod_click_utils["click.utils"]
    mod_click --> mod_click_core
    mod_click --> mod_click_decorators
    mod_click --> mod_click_exceptions
    mod_click --> mod_click_formatting
    mod_click --> mod_click_globals
    mod_click --> mod_click_parser
    mod_click --> mod_click_termui
    mod_click --> mod_click_types
    mod_click --> mod_click_utils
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
