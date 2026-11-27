"""SourceIO Character Builder.

Scans a rigged character scene into editable lists (meshes, materials,
flexes) and builds a SourceIO "model definition" node tree from them, so a
character can be compiled for Source Filmmaker without wiring nodes by hand.
Requires SourceIO (REDxEYE) to be installed and enabled.
"""

import bpy

from . import build, eyes, properties, scan, ui

classes = (*properties.classes, *scan.classes, *eyes.classes, *build.classes, *ui.classes)


def register():
    """Register all add-on classes and the ``Scene.sio_character`` settings."""
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.sio_character = bpy.props.PointerProperty(
        type=properties.SCB_Settings)


def unregister():
    """Unregister all add-on classes in reverse order."""
    del bpy.types.Scene.sio_character
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
