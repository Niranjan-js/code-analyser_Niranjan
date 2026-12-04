# Module Dependency Diagram — `click` (`cf19179e8e2f`)

- Total modules: `17`
- Resolved runtime import edges: `59`

```mermaid
flowchart LR
    mod_click["click\n144 LOC"]
    mod_click__compat["click._compat\n590 LOC"]
    mod_click__termui_impl["click._termui_impl\n970 LOC"]
    mod_click__textwrap["click._textwrap\n188 LOC"]
    mod_click__utils["click._utils\n45 LOC"]
    mod_click__winconsole["click._winconsole\n292 LOC"]
    mod_click_core(("click.core\n3825 LOC"))
    mod_click_decorators(("click.decorators\n625 LOC"))
    mod_click_exceptions["click.exceptions\n378 LOC"]
    mod_click_formatting["click.formatting\n320 LOC"]
    mod_click_globals["click.globals\n67 LOC"]
    mod_click_parser["click.parser\n533 LOC"]
    mod_click_shell_completion["click.shell_completion\n796 LOC"]
    mod_click_termui["click.termui\n1024 LOC"]
    mod_click_testing(("click.testing\n796 LOC"))
    mod_click_types["click.types\n1437 LOC"]
    mod_click_utils["click.utils\n676 LOC"]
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
