# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json

import pytest

from booking_server import Server


def _message(room: str, start: int, end: int) -> str:
    return json.dumps({'room': room, 'start': start, 'end': end})


@pytest.mark.trace('SRV-1001')
def test_book_known_room():
    server = Server(['Berlin'])
    assert server.book(_message('Berlin', 9, 10))
    assert not server.book(_message('Paris', 9, 10))


@pytest.mark.trace('SRV-1002')
def test_refuse_overlapping_booking():
    server = Server(['Berlin'])
    assert server.book(_message('Berlin', 9, 11))
    assert not server.book(_message('Berlin', 10, 12))
    assert server.book(_message('Berlin', 11, 12))


@pytest.mark.trace('SRV-1003')
def test_free_rooms():
    server = Server(['Berlin', 'Paris'])
    server.book(_message('Berlin', 9, 10))
    assert server.free_rooms(9) == ['Paris']
    assert server.free_rooms(10) == ['Berlin', 'Paris']
