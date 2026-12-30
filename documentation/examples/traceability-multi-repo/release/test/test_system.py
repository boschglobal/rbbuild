# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import pytest

from booking_app import booking_message, show_free_rooms
from booking_server import Server


# The published components work together
@pytest.mark.trace('REQ-0001', 'REQ-0003')
def test_book_room():
    server = Server(['Paris', 'Berlin', 'Rome'])
    assert server.book(booking_message('Berlin', 9, 10))
    assert show_free_rooms(server.free_rooms(9)) == 'Free rooms: Paris, Rome'
