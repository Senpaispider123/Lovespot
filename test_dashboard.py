import unittest
from types import SimpleNamespace as Obj
from aiohttp.test_utils import TestServer, TestClient
from dashboard import Dashboard, ORIGIN, COOKIE
from storage import Store


class Access(unittest.IsolatedAsyncioTestCase):
    async def test_dashboard(self):
        perms = Obj(manage_guild=True, moderate_members=False)
        member = Obj(display_name='Manager',guild_permissions=perms)
        guild = Obj(id=1,unavailable=False,name='Server',get_member=lambda uid: member,member_count=20,text_channels=[])
        db = Store(':memory:')
        self.addCleanup(db.db.close)
        dashboard = Dashboard(Obj(is_ready=lambda: True,guilds=[guild, Obj(**{**vars(guild),"id":3,"name":"Second"}), Obj(id=4,unavailable=False,get_member=lambda uid:None)]), db)
        async with TestClient(TestServer(dashboard.app)) as c:
            self.assertEqual((await c.get('/api')).status,401)
            key = dashboard.link(1,2).split('=')[-1]
            h = {'Origin':ORIGIN}
            r = await c.post('/login',json={'key':key},headers=h)
            self.assertEqual(r.status,200)
            self.assertEqual((await c.post('/login',json={'key':key},headers=h)).status,401)
            h['Cookie'] = COOKIE+'='+r.cookies[COOKIE].value
            data = await (await c.get('/api',headers=h)).json()
            self.assertEqual(set(data['servers']), {'1','3'})
            self.assertEqual((await c.get('/api?server=4',headers=h)).status,403)
            self.assertEqual((await c.post('/api?server=4',headers=h,json={})).status,403)
            for event in ['message','join','message','leave']:
                db.count(3,event)
            other = await (await c.get('/api?server=3',headers=h)).json()
            self.assertEqual(other['activity'][-1][1:], [2,1,1])
            self.assertEqual(len(other['activity']),30)
            self.assertEqual(db.activity(1)[-1][1:], [0,0,0])
            self.assertIsNone(data['warnings'])
            s = data['settings']
            body = dict(previous=s,settings=dict(s,prefix='?',replies=[['hello','Hi']]))
            self.assertEqual((await c.post('/api',json=body,headers={'Cookie':h['Cookie']})).status,403)
            self.assertEqual((await c.post('/api',json=body,headers=h)).status,200)
            self.assertEqual(db.get(1,'prefix'),'?')
            self.assertEqual(db.match_reply(1,'HELLO'),'Hi')
            self.assertIsNone(db.get(2,'prefix'))
            self.assertEqual((await c.post('/api',json=body,headers=h)).status,409)
            perms.manage_guild=False
            self.assertEqual((await c.get('/api',headers=h)).status,403)
            await c.post('/logout',json={},headers=h)
            self.assertEqual((await c.get('/api',headers=h)).status,401)
