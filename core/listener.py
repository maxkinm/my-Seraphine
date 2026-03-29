import asyncio
import websockets
import json
import base64
import ssl

class LCUListener:
    def __init__(self):
        self.handlers = {}

    def register_handler(self, uri, callback):
        self.handlers[uri] = callback

    async def start(self, port, token):
        auth = base64.b64encode(f"riot:{token}".encode()).decode()
        uri = f"wss://127.0.0.1:{port}/"
        ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

        headers = {"Authorization": f"Basic {auth}"}
        try:
            # 修复核心：max_size 设为 10MB，防止 message too big 报错
            async with websockets.connect(
                uri,
                additional_headers=headers,
                ssl=ssl_context,
                subprotocols=['wamp'],
                max_size=10 * 1024 * 1024 
            ) as ws:
                print(f"🌐 WebSocket 已就绪 (端口: {port})")
                await ws.send(json.dumps([5, "OnJsonApiEvent"]))
                while True:
                    msg = await ws.recv()
                    data = json.loads(msg)
                    if len(data) >= 3 and isinstance(data[2], dict):
                        event_uri = data[2].get('uri')
                        event_data = data[2].get('data')
                        if event_uri in self.handlers:
                            handler = self.handlers[event_uri]
                            if asyncio.iscoroutinefunction(handler):
                                await handler(event_data)
                            else:
                                handler(event_data)
        except Exception as e:
            print(f"❌ 监听异常: {e}")
            raise e

lcu_listener = LCUListener()