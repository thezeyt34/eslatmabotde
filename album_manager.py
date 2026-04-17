import asyncio
from collections import defaultdict


class AlbumCollector:
    def __init__(self):
        self.albums = defaultdict(list)
        self.tasks = {}

    async def add_message(self, message, callback):
        media_group_id = message.media_group_id
        if not media_group_id:
            return

        self.albums[media_group_id].append(message)

        if media_group_id in self.tasks:
            self.tasks[media_group_id].cancel()

        self.tasks[media_group_id] = asyncio.create_task(
            self._finalize(media_group_id, callback)
        )

    async def _finalize(self, media_group_id, callback):
        try:
            await asyncio.sleep(1.2)
            messages = self.albums.pop(media_group_id, [])
            if messages:
                await callback(messages)
        except asyncio.CancelledError:
            pass
        finally:
            self.tasks.pop(media_group_id, None)