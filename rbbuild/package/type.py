# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from enum import Enum, auto


# Definitions from CycloneDX 1.6: https://cyclonedx.org/docs/1.6/json/#components_items_type
# In CycloneDX, a "package" is also a component. This doesn't really match with the rbbuild
# model, however, we also do not apply a type to a Component.
class PackageType(Enum):
    APPLICATION            = 0        # default, if not defined otherwise
    FRAMEWORK              = auto()
    LIBRARY                = auto()
    CONTAINER              = auto()
    PLATFORM               = auto()
    OPERATING_SYSTEM       = auto()
    DEVICE                 = auto()
    DEVICE_DRIVER          = auto()
    FIRMWARE               = auto()
    FILE                   = auto()
    MACHINE_LEARNING_MODEL = auto()
    DATA                   = auto()
    CRYPTOGRAPHIC_ASSET    = auto()

    # Returns CycloneDX 1.6 strings of a component.type object
    def __str__(self) -> str:
        return self.name.lower().replace('_', '-')


    @classmethod
    def from_string(cls, value: str) -> 'PackageType':
        return getattr(cls, value.upper().replace('-', '_'))

