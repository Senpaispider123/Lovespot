import unittest
from unittest.mock import patch
from types import SimpleNamespace as Obj
import voice_tools as music


class MusicTests(unittest.IsolatedAsyncioTestCase):
    def test_order(self):
        def tracks(query, channel, video=None, source='ytsearch'):
            return [music.Track(source, 'node', 'encoded', channel)]
        with patch.object(music.music_node,'ready',True), patch.object(music,'node_tracks',tracks), \
            patch.object(music,'search_audius',return_value=music.Track('Audius','audius','id',None)), \
            patch.object(music.catalogs,'jamendo',return_value=[]), patch.object(music.catalogs,'archive',return_value=[]), \
            patch.object(music.catalogs,'commons',return_value=[]):
            self.assertEqual(music.search_song('Dollar by G Khan',None).label,'scsearch')
            self.assertEqual(music.search_song('audius: piano',None).label,'Audius')
            self.assertEqual(music.search_song('youtube: piano',None).label,'ytsearch')

    async def test_join_required(self):
        from bot import music_request
        answer=await music_request(Obj(guild=Obj(id=111),voice=None),None,'play','lofi')
        self.assertIn('Join',answer)
