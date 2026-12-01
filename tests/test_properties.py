"""Saved settings keep their meaning across add-on versions."""

import unittest

from sourceio_character_builder.properties import SCB_MaterialRow, SCB_MeshRow


def numbers(cls, prop):
    return {item.identifier: item.value for item in cls.bl_rna.properties[prop].enum_items}


class StoredChoicesTest(unittest.TestCase):
    # .blend files store enum choices as numbers: existing numbers must never change.
    def test_role_numbers(self):
        self.assertEqual(numbers(SCB_MeshRow, 'role'),
                         {'MODEL': 0, 'BODYGROUP': 1, 'SKIP': 2, 'EYE': 3})

    def test_shader_numbers(self):
        # 1 was Teeth (removed: broken in SFM; Scan turns it into VertexLitGeneric)
        self.assertEqual(numbers(SCB_MaterialRow, 'shader'),
                         {'VERTEXLIT': 0, 'EYEREFRACT': 2, 'UNLIT': 3, 'EYES': 4})


if __name__ == '__main__':
    unittest.main()
