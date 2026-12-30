# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json


def booking_message(room: str, start: int, end: int) -> str:
    return json.dumps({'room': room, 'start': start, 'end': end})


def show_free_rooms(rooms: list[str]) -> str:
    return 'Free rooms: ' + ', '.join(sorted(rooms))
