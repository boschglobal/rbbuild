# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json


class Server:
    def __init__(self, rooms: list[str]):
        self.bookings = {room: [] for room in rooms}


    def book(self, message: str) -> bool:
        booking = json.loads(message)
        start, end = booking['start'], booking['end']
        booked = self.bookings.get(booking['room'])
        if booked is None or any(start < e and s < end for s, e in booked):
            return False
        booked.append((start, end))
        return True


    def free_rooms(self, hour: int) -> list[str]:
        return [room for room, booked in self.bookings.items()
                if not any(s <= hour < e for s, e in booked)]
