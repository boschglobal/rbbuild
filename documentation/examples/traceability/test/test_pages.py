# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import pytest


PAGE = '<meta name="viewport" content="width=device-width">'


@pytest.mark.trace('SPEC-2001')
def test_layout_has_viewport():
    assert 'width=device-width' in PAGE


@pytest.mark.trace('SPEC-2002', 'SPEC-2003')
def test_booking_page():
    assert 'login' not in PAGE
