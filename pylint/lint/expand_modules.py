# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path
from re import Pattern

from astroid import modutils

from pylint.typing import ErrorDescriptionDict, ModuleDescriptionDict


def _is_namespace_package_path(inner_path: str, parts: list[str]) -> bool:
    """Consider existing directories as namespace packages (PEP 420)."""
    return os.path.isdir(os.path.join(inner_path, *parts))


def _modpath_from_file(filename: str, is_namespace: bool, path: list[str]) -> list[str]:
    def _is_package_cb(inner_path: str, parts: list[str]) -> bool:
        return modutils.check_modpath_has_init(inner_path, parts) or is_namespace

    try:
        return modutils.modpath_from_file_with_callback(  # type: ignore[no-any-return]
            filename, path=path, is_package_cb=_is_package_cb
        )
    except ImportError:
        # check_modpath_has_init() consults is_namespace() from astroid, which reports
        # "not a namespace package" for a builtin module such as time and for a
        # module found in sys.modules such as json, without looking at the directory
        # the name is resolved from. Retry without requiring __init__.py files to
        # still resolve such packages.
        # See https://github.com/pylint-dev/pylint/issues/10278
        # TODO: Remove this retry once the minimum astroid version has an
        # is_namespace() that only looks at the given path for these names too.
        return modutils.modpath_from_file_with_callback(  # type: ignore[no-any-return]
            filename, path=path, is_package_cb=_is_namespace_package_path
        )


def discover_package_path(modulepath: str, source_roots: Sequence[str]) -> str:
    """Discover package path from one its modules and source roots."""
    dirname = os.path.realpath(os.path.expanduser(modulepath))
    if not os.path.isdir(dirname):
        dirname = os.path.dirname(dirname)

    # Look for a source root that contains the module directory
    for source_root in source_roots:
        source_root = os.path.realpath(os.path.expanduser(source_root))
        if os.path.commonpath([source_root, dirname]) in [dirname, source_root]:
            return source_root

    # Fall back to legacy discovery by looking for __init__.py upwards as
    # it's the only way given that source root was not found or was not provided
    while True:
        if not os.path.exists(os.path.join(dirname, "__init__.py")):
            return dirname
        old_dirname = dirname
        dirname = os.path.dirname(dirname)
        if old_dirname == dirname:
            return os.getcwd()


def _is_in_ignore_list_re(element: str, ignore_list_re: list[Pattern[str]]) -> bool:
    """Determines if the element is matched in a regex ignore-list."""
    return any(file_pattern.match(element) for file_pattern in ignore_list_re)


def _is_ignored_file(
    element: str,
    ignore_list: list[str],
    ignore_list_re: list[Pattern[str]],
    ignore_list_paths_re: list[Pattern[str]],
) -> bool:
    element = os.path.normpath(element)
    basename = Path(element).absolute().name
    return (
        basename in ignore_list
        or _is_in_ignore_list_re(basename, ignore_list_re)
        or _is_in_ignore_list_re(element, ignore_list_paths_re)
    )


def _is_case_insensitive_fs() -> bool:
    """Return ``True`` only on Windows, where paths are case-insensitive by default.

    Only Windows needs the input paths rewritten to match the disk. The explicit
    platform check keeps the extra file system calls off every other host.
    """
    return os.name == "nt"


def _list_directory(directory: str) -> list[str]:
    """Return the names in ``directory``, or nothing if it cannot be read."""
    try:
        return os.listdir(directory or os.curdir)
    except OSError:
        return []


def _canonical_case_path(
    path: str, listings: dict[str, list[str]] | None = None
) -> str:
    """Return ``path`` spelled with the capitalization the file system uses.

    Case-insensitive file systems accept ``tests/Sandpit/mod.py`` for
    ``tests/sandpit/mod.py``. The module name derived from such a path keeps the
    capitalization of the input, so a single file is seen as two modules: it can
    trigger messages such as ``invalid-name`` and be linted twice when both
    spellings are given. Only the capitalization is replaced, so symlinks are
    left untouched and paths that do not exist are returned unchanged.

    ``listings`` keeps the directory listings between calls, so that the
    directories shared by many paths are only listed once.
    """
    if not _is_case_insensitive_fs():
        return path
    if listings is None:
        listings = {}
    head, tail = os.path.split(path)
    if head == path:
        return path
    if head:
        head = _canonical_case_path(head, listings)
    if head not in listings:
        listings[head] = _list_directory(head)
    names = listings[head]
    if tail in names:
        return os.path.join(head, tail)
    expected = tail.casefold()
    for name in names:
        if name.casefold() == expected:
            try:
                if Path(head, name).samefile(Path(head, tail)):
                    return os.path.join(head, name)
            except OSError:
                pass
    return os.path.join(head, tail)


# pylint: disable = too-many-locals, too-many-statements
def expand_modules(
    files_or_modules: Sequence[str],
    source_roots: Sequence[str],
    ignore_list: list[str],
    ignore_list_re: list[Pattern[str]],
    ignore_list_paths_re: list[Pattern[str]],
) -> tuple[dict[str, ModuleDescriptionDict], list[ErrorDescriptionDict]]:
    """Take a list of files/modules/packages and return the list of tuple
    (file, module name) which have to be actually checked.
    """
    result: dict[str, ModuleDescriptionDict] = {}
    errors: list[ErrorDescriptionDict] = []
    path = sys.path.copy()
    listings: dict[str, list[str]] = {}

    for something in files_or_modules:
        if _is_ignored_file(
            something, ignore_list, ignore_list_re, ignore_list_paths_re
        ):
            result[something] = {
                "path": something,
                "name": "",
                "isarg": False,
                "basepath": something,
                "basename": "",
                "isignored": True,
            }
            continue
        # Case-insensitive file systems accept a path spelled differently from the
        # file system's own capitalization: use the latter so that the derived
        # module name and path stay the same for differently cased inputs. Ignore
        # lists above keep matching the path as it was given.
        something = _canonical_case_path(something, listings)
        basename = os.path.basename(something)
        module_package_path = discover_package_path(something, source_roots)
        additional_search_path = [".", module_package_path, *path]
        if os.path.exists(something):
            # this is a file or a directory
            try:
                modname = ".".join(
                    _modpath_from_file(something, False, path=additional_search_path)
                )
            except ImportError:
                modname = os.path.splitext(basename)[0]
            if os.path.isdir(something):
                filepath = os.path.join(something, "__init__.py")
            else:
                filepath = something
        else:
            # suppose it's a module or package
            modname = something
            try:
                filepath = modutils.file_from_modpath(
                    modname.split("."), path=additional_search_path
                )
                if filepath is None:
                    continue
            except ImportError as ex:
                errors.append({"key": "fatal", "mod": modname, "ex": ex})
                continue
        filepath = os.path.normpath(filepath)
        modparts = (modname or something).split(".")
        try:
            spec = modutils.file_info_from_modpath(
                modparts, path=additional_search_path
            )
        except ImportError:
            # Might not be acceptable, don't crash.
            is_namespace = not os.path.exists(filepath)
            is_directory = os.path.isdir(something)
        else:
            # A module found by name may shadow an explicitly supplied directory.
            is_namespace = modutils.is_namespace(spec) or (
                os.path.isdir(something) and not os.path.exists(filepath)
            )
            is_directory = modutils.is_directory(spec)
        if not is_namespace:
            default: ModuleDescriptionDict = {
                "path": filepath,
                "name": modname,
                "isarg": True,
                "basepath": filepath,
                "basename": modname,
                "isignored": False,
            }
            result.setdefault(filepath, default)["isarg"] = True
        has_init = (
            modparts[-1] != "__init__" and os.path.basename(filepath) == "__init__.py"
        )
        if has_init or is_namespace or is_directory:
            for subfilepath in sorted(
                modutils.get_module_files(
                    os.path.dirname(filepath) or ".", ignore_list, list_all=is_namespace
                )
            ):
                subfilepath = os.path.normpath(subfilepath)
                if filepath == subfilepath:
                    continue
                if _is_ignored_file(
                    subfilepath, ignore_list, ignore_list_re, ignore_list_paths_re
                ):
                    result[subfilepath] = {
                        "path": subfilepath,
                        "name": "",
                        "isarg": False,
                        "basepath": subfilepath,
                        "basename": "",
                        "isignored": True,
                    }
                    continue

                modpath = _modpath_from_file(
                    subfilepath, is_namespace, path=additional_search_path
                )
                submodname = ".".join(modpath)
                # Preserve arg flag if module is also explicitly given.
                isarg = subfilepath in result and result[subfilepath]["isarg"]
                result[subfilepath] = {
                    "path": subfilepath,
                    "name": submodname,
                    "isarg": isarg,
                    "basepath": filepath,
                    "basename": modname,
                    "isignored": False,
                }
    return result, errors
