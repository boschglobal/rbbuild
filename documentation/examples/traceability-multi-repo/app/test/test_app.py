# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json

import pytest

from booking_app import booking_message, show_free_rooms


@pytest.mark.trace('APP-1001')
def test_booking_message():
    assert json.loads(booking_message('Berlin', 9, 10)) == {
        'room': 'Berlin', 'start': 9, 'end': 10}


@pytest.mark.trace('APP-1002')
def test_free_rooms_are_sorted():
    assert show_free_rooms(['Paris', 'Berlin']) == 'Free rooms: Berlin, Paris'
