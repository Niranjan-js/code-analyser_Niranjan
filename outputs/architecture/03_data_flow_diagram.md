# Data-Flow Diagram — `click` (`cf19179e8e2f`)

Traced directly from AST method definitions:
- `Command` in `src/click/core.py:960`
- `Context` in `src/click/core.py:213`
- `Parameter` in `src/click/core.py:2209`
- `Option` in `src/click/core.py:2891`
- `_OptionParser` in `src/click/parser.py`

```mermaid
sequenceDiagram
    participant Caller as CLI / CliRunner
    participant Cmd as Command (src/click/core.py)
    participant Ctx as Context (src/click/core.py)
    participant Parser as _OptionParser (src/click/parser.py)
    participant Param as Option/Argument/Parameter
    Caller->>Cmd: main(args, prog_name)
    Cmd->>Ctx: make_context(info_name, args)
    Cmd->>Parser: parse_args(ctx, args)
    Parser-->>Cmd: opts, remaining_args, param_order
    loop iter_params_for_processing
        Cmd->>Param: handle_parse_result(ctx, opts, args)
        Param->>Param: consume_value -> resolve_envvar_value / default_map / default
        Param->>Param: process_value -> type_cast_value -> callback
        Param->>Ctx: ctx.params[name] & ctx.set_parameter_source
    end
    Cmd->>Cmd: invoke(ctx) -> ctx.invoke(callback, **ctx.params)
    Cmd-->>Caller: return value / ctx.exit()
```
