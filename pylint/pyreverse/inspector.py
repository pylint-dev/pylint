# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

# Errors to fix: remove a line once the file is clean for it
# pyright: reportArgumentType=false
# pyright: reportAttributeAccessIssue=false
# pyright: reportCallIssue=false

"""Visitor doing some post-processing on the astroid tree.

Try to resolve definitions (namespace) dictionary, relationship...
"""

from __future__ import annotations

import os
import traceback
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator, Sequence

import astroid
import astroid.exceptions
import astroid.modutils
from astroid import nodes
from astroid.typing import InferenceResult

from pylint import constants
from pylint.checkers.utils import is_module_member, safe_infer
from pylint.pyreverse import utils
from pylint.pyreverse.node_info import ClassInfo, FunctionInfo, InfoDict, ModuleInfo

_WrapperFuncT = Callable[
    [Callable[[str], nodes.Module], str, bool], nodes.Module | None
]


def _astroid_wrapper(
    func: Callable[[str], nodes.Module],
    modname: str,
    verbose: bool = False,
) -> nodes.Module | None:
    if verbose:
        print(f"parsing {modname}...")
    try:
        return func(modname)
    except astroid.exceptions.AstroidBuildingError as exc:
        print(exc)
    except Exception:  # pylint: disable=broad-except
        traceback.print_exc()
    return None


class IdGeneratorMixIn:
    """Mixin adding the ability to generate integer uid."""

    def __init__(self, start_value: int = 0) -> None:
        self.id_count = start_value

    def init_counter(self, start_value: int = 0) -> None:
        """Init the id counter."""
        self.id_count = start_value

    def generate_id(self) -> int:
        """Generate a new identifier."""
        self.id_count += 1
        return self.id_count


class Project:
    """A project handle a set of modules / packages."""

    def __init__(self, name: str = ""):
        self.name = name
        self.uid: int | None = None
        self.path: str = ""
        self.modules: list[nodes.Module] = []
        self.locals: dict[str, nodes.Module] = {}
        self.__getitem__ = self.locals.__getitem__
        self.__iter__ = self.locals.__iter__
        self.values = self.locals.values
        self.keys = self.locals.keys
        self.items = self.locals.items

    def add_module(self, node: nodes.Module) -> None:
        self.locals[node.name] = node
        self.modules.append(node)

    def get_module(self, name: str) -> nodes.Module:
        return self.locals[name]

    def get_children(self) -> list[nodes.Module]:
        return self.modules

    def __repr__(self) -> str:
        return f"<Project {self.name!r} at {id(self)} ({len(self.modules)} modules)>"


class Linker(IdGeneratorMixIn, utils.LocalsVisitor):
    """Walk on the project tree and resolve relationships.

    Analysis data is stored in info dictionaries (class_info, module_info,
    function_info). See node_info module for details
    on the stored attributes.

    If tag=True, unique identifiers are generated for visited nodes.
    """

    def __init__(self, project: Project, tag: bool = False) -> None:
        IdGeneratorMixIn.__init__(self)
        utils.LocalsVisitor.__init__(self)
        # tag nodes or not
        self.tag = tag
        # visited project
        self.project = project

        # Info storage (auto-creating dicts)
        self.class_info: InfoDict[nodes.ClassDef, ClassInfo] = InfoDict(ClassInfo)
        self.module_info: InfoDict[nodes.Module, ModuleInfo] = InfoDict(ModuleInfo)
        self.function_info: InfoDict[nodes.FunctionDef, FunctionInfo] = InfoDict(
            FunctionInfo
        )
        self._handled_assigns: set[nodes.AssignName] = set()

        # Chain: Composition → Aggregation → Association
        self.compositions_handler = CompositionsHandler()
        aggregation_handler = AggregationsHandler()
        self.associations_handler = AssociationsHandler()

        self.compositions_handler.set_next(aggregation_handler)
        aggregation_handler.set_next(self.associations_handler)

    def visit_project(self, node: Project) -> None:
        """Visit a pyreverse.utils.Project node and optionally assign a unique id."""
        if self.tag:
            node.uid = self.generate_id()
        for module in node.modules:
            self.visit(module)

    def visit_module(self, node: nodes.Module) -> None:
        """Visit an nodes.Module node and optionally assign a unique id."""
        info = self.module_info[node]
        if self.tag:
            info.uid = self.generate_id()

    def visit_classdef(self, node: nodes.ClassDef) -> None:
        """Visit an nodes.Class node and optionally assign a unique id."""
        info = self.class_info[node]
        if self.tag:
            info.uid = self.generate_id()
        # resolve ancestors
        for baseobj in node.ancestors(recurs=False):
            base_info = self.class_info[baseobj]
            base_info.specializations.append(node)
        # resolve instance attributes
        for assignattrs in tuple(node.instance_attrs.values()):
            for assignattr in assignattrs:
                if isinstance(assignattr, nodes.Unknown):
                    continue
                # Brains (namedtuple, argparse) add ``EmptyNode`` placeholders
                # with an ``attrname`` but no value: no relationship to draw.
                if not isinstance(assignattr, nodes.EmptyNode):
                    self.compositions_handler.handle(assignattr, node, info)
                self.handle_assignattr_type(assignattr, info)

        # Process class attributes
        for local_nodes in node.locals.values():
            for local_node in local_nodes:
                if not isinstance(local_node, nodes.AssignName):
                    continue
                if isinstance(local_node.parent, nodes.Assign):
                    self.compositions_handler.handle(local_node, node, info)
                elif isinstance(local_node.parent, nodes.AnnAssign):
                    self.associations_handler.handle(local_node, node, info)

    def visit_functiondef(self, node: nodes.FunctionDef) -> None:
        """Visit an nodes.Function node and optionally assign a unique id."""
        info = self.function_info[node]
        if self.tag:
            info.uid = self.generate_id()

    def visit_assignname(self, node: nodes.AssignName) -> None:
        """Visit an AssignName node and update locals_type for its frame."""
        # avoid double parsing done by different Linkers.visit running over the same project:
        if node in self._handled_assigns:
            return
        self._handled_assigns.add(node)

        if node.name in node.frame():
            frame = node.frame()
        else:
            # the name has been defined as 'global' in the frame and belongs
            # there.
            frame = node.root()

        # Get the info object for the frame
        if isinstance(frame, nodes.ClassDef):
            locals_type = self.class_info[frame].locals_type
        elif isinstance(frame, nodes.FunctionDef):
            locals_type = self.function_info[frame].locals_type
        else:
            locals_type = self.module_info[frame].locals_type

        current = locals_type[node.name]
        locals_type[node.name] = list(set(current) | utils.infer_node(node))

    @staticmethod
    def handle_assignattr_type(node: nodes.AssignAttr, info: ClassInfo) -> None:
        """Handle an astroid.assignattr node.

        handle instance_attrs_type
        """
        current = set(info.instance_attrs_type[node.attrname])
        info.instance_attrs_type[node.attrname] = list(current | utils.infer_node(node))

    def visit_import(self, node: nodes.Import) -> None:
        """Visit an nodes.Import node.

        resolve module dependencies
        """
        context_file = node.root().file
        for name in node.names:
            relative = astroid.modutils.is_relative(name[0], context_file)
            self._imported_module(node, name[0], relative)

    def visit_importfrom(self, node: nodes.ImportFrom) -> None:
        """Visit an nodes.ImportFrom node.

        resolve module dependencies
        """
        basename = node.modname
        context_file = node.root().file
        if context_file is not None:
            relative = astroid.modutils.is_relative(basename, context_file)
        else:
            relative = False
        for name in node.names:
            if name[0] == "*":
                continue
            # analyze dependencies
            fullname = f"{basename}.{name[0]}"
            if fullname.find(".") > -1:
                try:
                    fullname = astroid.modutils.get_module_part(fullname, context_file)
                except ImportError:
                    continue
            if fullname != basename:
                self._imported_module(node, fullname, relative)

    def compute_module(self, context_name: str, mod_path: str) -> bool:
        """Should the module be added to dependencies ?"""
        package_dir = os.path.dirname(self.project.path)
        if context_name == mod_path:
            return False
        # astroid does return a boolean but is not typed correctly yet

        return astroid.modutils.module_in_path(mod_path, (package_dir,))  # type: ignore[no-any-return]

    def _imported_module(
        self, node: nodes.Import | nodes.ImportFrom, mod_path: str, relative: bool
    ) -> None:
        """Notify an imported module, used to analyze dependencies."""
        module = node.root()
        context_name = module.name
        if relative:
            mod_path = f"{'.'.join(context_name.split('.')[:-1])}.{mod_path}"
        if self.compute_module(context_name, mod_path):
            # handle dependencies
            info = self.module_info[module]
            if mod_path not in info.depends:
                info.depends.append(mod_path)


class RelationshipHandlerInterface(ABC):
    @abstractmethod
    def set_next(
        self, handler: RelationshipHandlerInterface
    ) -> RelationshipHandlerInterface:
        raise NotImplementedError()

    @abstractmethod
    def handle(
        self,
        node: nodes.AssignAttr | nodes.AssignName,
        parent: nodes.ClassDef,
        info: ClassInfo,
    ) -> None:
        raise NotImplementedError()


class AbstractRelationshipHandler(RelationshipHandlerInterface):
    """
    Chain of Responsibility for handling types of relationships, useful
    to expand in the future if we want to add more distinct relationships.

    Every link of the chain checks if it's a certain type of relationship.
    If no relationship is found it's set as a generic relationship in `relationships_type`.

    The default chaining behavior is implemented inside the base handler
    class.
    """

    _next_handler: RelationshipHandlerInterface

    def set_next(
        self, handler: RelationshipHandlerInterface
    ) -> RelationshipHandlerInterface:
        self._next_handler = handler
        return handler

    @abstractmethod
    def handle(
        self,
        node: nodes.AssignAttr | nodes.AssignName,
        parent: nodes.ClassDef,
        info: ClassInfo,
    ) -> None:
        if self._next_handler:
            self._next_handler.handle(node, parent, info)


class CompositionsHandler(AbstractRelationshipHandler):
    """Handle composition relationships where parent creates child objects."""

    def handle(
        self,
        node: nodes.AssignAttr | nodes.AssignName,
        parent: nodes.ClassDef,
        info: ClassInfo,
    ) -> None:
        # If the node is not part of an assignment, pass to next handler
        if not isinstance(node.parent, (nodes.AnnAssign, nodes.Assign)):
            super().handle(node, parent, info)
            return

        value = node.parent.value

        # Extract the name to handle both AssignAttr and AssignName nodes
        name = node.attrname if isinstance(node, nodes.AssignAttr) else node.name

        # Composition: direct object creation (self.x = P())
        if isinstance(value, nodes.Call):
            inferred_types = utils.infer_node(node)
            element_types = extract_element_types(inferred_types)

            # Resolve nodes to actual class definitions
            resolved_types = resolve_to_class_def(element_types)

            current = set(info.compositions_type[name])
            info.compositions_type[name] = list(current | resolved_types)
            return

        # Composition: comprehensions with object creation (self.x = [P() for ...])
        if isinstance(
            value, (nodes.ListComp, nodes.DictComp, nodes.SetComp, nodes.GeneratorExp)
        ):
            if isinstance(value, nodes.DictComp):
                element = value.value
            else:
                element = value.elt

            # If the element is a Call (object creation), it's composition
            if isinstance(element, nodes.Call):
                inferred_types = utils.infer_node(node)
                element_types = extract_element_types(inferred_types)

                # Resolve nodes to actual class definitions
                resolved_types = resolve_to_class_def(element_types)

                current = set(info.compositions_type[name])
                info.compositions_type[name] = list(current | resolved_types)
                return

        # Not a composition, pass to next handler
        super().handle(node, parent, info)


class AggregationsHandler(AbstractRelationshipHandler):
    """Handle aggregation relationships where parent receives child objects."""

    def handle(
        self,
        node: nodes.AssignAttr | nodes.AssignName,
        parent: nodes.ClassDef,
        info: ClassInfo,
    ) -> None:
        # If the node is not part of an assignment, pass to next handler
        if not isinstance(node.parent, (nodes.AnnAssign, nodes.Assign)):
            super().handle(node, parent, info)
            return

        value = node.parent.value

        # Extract the name to handle both AssignAttr and AssignName nodes
        name = node.attrname if isinstance(node, nodes.AssignAttr) else node.name

        # Aggregation: direct assignment (self.x = x)
        if isinstance(value, nodes.Name):
            inferred_types = utils.infer_node(node)
            element_types = extract_element_types(inferred_types)

            # Resolve nodes to actual class definitions
            resolved_types = resolve_to_class_def(element_types)

            current = set(info.aggregations_type[name])
            info.aggregations_type[name] = list(current | resolved_types)
            return

        # Aggregation: comprehensions without object creation (self.x = [existing_obj for ...])
        if isinstance(
            value, (nodes.ListComp, nodes.DictComp, nodes.SetComp, nodes.GeneratorExp)
        ):
            if isinstance(value, nodes.DictComp):
                element = value.value
            else:
                element = value.elt

            # If the element is a Name, it means it's an existing object, so it's aggregation
            if isinstance(element, nodes.Name):
                inferred_types = utils.infer_node(node)
                element_types = extract_element_types(inferred_types)

                # Resolve nodes to actual class definitions
                resolved_types = resolve_to_class_def(element_types)

                current = set(info.aggregations_type[name])
                info.aggregations_type[name] = list(current | resolved_types)
                return

        # Not an aggregation, pass to next handler
        super().handle(node, parent, info)


class AssociationsHandler(AbstractRelationshipHandler):
    """Handle regular association relationships."""

    def handle(
        self,
        node: nodes.AssignAttr | nodes.AssignName,
        parent: nodes.ClassDef,
        info: ClassInfo,
    ) -> None:
        # Extract the name to handle both AssignAttr and AssignName nodes
        name = node.attrname if isinstance(node, nodes.AssignAttr) else node.name

        # Type annotation only (x: P) -> Association
        # BUT only if there's no actual assignment (to avoid duplicates)
        if isinstance(node.parent, nodes.AnnAssign) and node.parent.value is None:
            inferred_types = utils.infer_node(node)
            element_types = extract_element_types(inferred_types)

            # Resolve nodes to actual class definitions
            resolved_types = resolve_to_class_def(element_types)

            current = set(info.associations_type[name])
            info.associations_type[name] = list(current | resolved_types)
            return

        # Everything else is also association (fallback)
        current = set(info.associations_type[name])
        inferred_types = utils.infer_node(node)
        element_types = extract_element_types(inferred_types)

        # Resolve Name nodes to actual class definitions
        resolved_types = resolve_to_class_def(element_types)
        info.associations_type[name] = list(current | resolved_types)


def resolve_to_class_def(types: Iterable[nodes.NodeNG]) -> set[nodes.ClassDef]:
    """Resolve a set of nodes to ClassDef nodes."""
    class_defs = set()
    for node in types:
        if isinstance(node, nodes.ClassDef):
            class_defs.add(node)
        elif isinstance(node, (nodes.Name, nodes.Attribute)):
            inferred = safe_infer(node)
            # ``type[A]`` and type variables are inferred as placeholder classes that
            # do not belong to any module
            if isinstance(inferred, nodes.ClassDef) and inferred.root().name:
                class_defs.add(inferred)
        elif isinstance(node, astroid.Instance):
            # Instance of a class -> get the actual class
            class_defs.add(node._proxied)
    return class_defs


def _iter_annotation_names(
    annotation: nodes.NodeNG,
) -> Iterator[nodes.Name | nodes.Attribute]:
    """Yield the names used in an annotation, however deep they are nested."""
    match annotation:
        case nodes.Name() | nodes.Attribute():
            yield annotation
        case nodes.Subscript(
            slice=nodes.Tuple(elts=[annotated, *_])
        ) if is_module_member(
            annotation.value, "typing.Annotated", "typing_extensions.Annotated"
        ):
            # the other elements are metadata, not types
            yield from _iter_annotation_names(annotated)
        case nodes.Subscript() | nodes.BinOp() | nodes.Tuple():
            for child in annotation.get_children():
                yield from _iter_annotation_names(child)


def extract_element_types(
    inferred_types: Iterable[InferenceResult],
) -> set[nodes.NodeNG]:
    """Extract the element types of the annotations found in ``inferred_types``.

    An annotation such as ``dict[str, list[A | None]]`` is replaced by all the names it
    is made of. Direct types (like a class) are kept as they are.
    """
    element_types: set[nodes.NodeNG] = set()

    for inferred_type in inferred_types:
        if isinstance(inferred_type, (nodes.Subscript, nodes.BinOp)):
            element_types.update(_iter_annotation_names(inferred_type))
        else:
            element_types.add(inferred_type)

    return element_types


def project_from_files(
    files: Sequence[str],
    func_wrapper: _WrapperFuncT = _astroid_wrapper,
    project_name: str = "no name",
    black_list: tuple[str, ...] = constants.DEFAULT_IGNORE_LIST,
    verbose: bool = False,
) -> Project:
    """Return a Project from a list of files or modules."""
    # build the project representation
    astroid_manager = astroid.MANAGER
    project = Project(project_name)
    for something in files:
        if not os.path.exists(something):
            fpath = astroid.modutils.file_from_modpath(something.split("."))
        elif os.path.isdir(something):
            fpath = os.path.join(something, "__init__.py")
        else:
            fpath = something
        ast = func_wrapper(astroid_manager.ast_from_file, fpath, verbose)
        if ast is None:
            continue
        project.path = project.path or ast.file
        project.add_module(ast)
        base_name = ast.name
        # recurse in package except if __init__ was explicitly given
        if ast.package and something.find("__init__") == -1:
            # recurse on others packages / modules if this is a package
            for fpath in astroid.modutils.get_module_files(
                os.path.dirname(ast.file), black_list
            ):
                ast = func_wrapper(astroid_manager.ast_from_file, fpath, verbose)
                if ast is None or ast.name == base_name:
                    continue
                project.add_module(ast)
    return project
