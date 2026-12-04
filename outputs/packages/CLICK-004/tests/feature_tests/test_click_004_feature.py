"""
Feature tests for CLICK-004: Configurable Argument Normalization Hooks.
Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
"""
from __future__ import annotations

import click
from click.testing import CliRunner


def test_option_normalizer_before_type_conversion():
    from click import normalizers

    @click.command()
    @click.option("--name", normalizer=normalizers.chain(normalizers.strip, normalizers.lower))
    @click.option("--count", type=int, normalizer=normalizers.strip)
    def cli(name, count):
        click.echo(f"{name}|{count + 1}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--name", "  ALICE  ", "--count", "  41  "])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "alice|42"


def test_argument_normalizer_and_slugify():
    from click import normalizers

    @click.command()
    @click.argument("slug", normalizer=normalizers.chain(normalizers.strip, normalizers.slugify))
    def publish(slug):
        click.echo(slug)

    runner = CliRunner()
    result = runner.invoke(publish, ["  My New Feature!  "])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "my-new-feature"


def test_normalizer_with_multiple_and_nargs():
    from click import normalizers

    @click.command()
    @click.option("--tag", multiple=True, normalizer=normalizers.upper)
    @click.argument("pair", nargs=2, normalizer=normalizers.strip)
    def tagger(tag, pair):
        click.echo(f"{','.join(tag)}|{pair[0]}:{pair[1]}")

    runner = CliRunner()
    result = runner.invoke(tagger, ["--tag", "dev", "--tag", "qa", "  foo ", " bar  "])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "DEV,QA|foo:bar"


def test_builtin_normalizer_functions():
    from click import normalizers

    assert normalizers.strip("  hello  ") == "hello"
    assert normalizers.lower("HeLLo") == "hello"
    assert normalizers.upper("hello") == "HELLO"
    assert normalizers.slugify("Café & Bar 2026!") == "cafe-bar-2026"
