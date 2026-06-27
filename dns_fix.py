"""
DNS Fix — Forces edge-tts to resolve speech.platform.bing.com via Google DNS.
Patches BOTH socket.getaddrinfo (sync) AND aiohttp's async resolver.
"""
import socket
import os

# Known IP for speech.platform.bing.com (resolved via nslookup 8.8.8.8)
_BING_TTS_IP = "150.171.28.10"

# Patch 1: socket.getaddrinfo (used by sync code)
_orig_getaddrinfo = socket.getaddrinfo

def _fixed_getaddrinfo(host, port, *args, **kwargs):
    if host == "speech.platform.bing.com":
        return _orig_getaddrinfo(_BING_TTS_IP, port, *args, **kwargs)
    return _orig_getaddrinfo(host, port, *args, **kwargs)

socket.getaddrinfo = _fixed_getaddrinfo

# Patch 2: Force aiohttp to use ThreadedResolver (which uses socket.getaddrinfo)
# instead of aiodns (which uses its own broken DNS)
try:
    from aiohttp import resolver
    _orig_init = resolver.ThreadedResolver.__init__
    
    class _FixedResolver(resolver.ThreadedResolver):
        async def resolve(self, host, port=0, family=socket.AF_INET):
            if host == "speech.platform.bing.com":
                host = _BING_TTS_IP
            return await super().resolve(host, port, family)
    
    # Monkey-patch the resolver module so aiohttp uses our fixed resolver
    resolver.ThreadedResolver = _FixedResolver
    
    # Also patch the connector to use ThreadedResolver by default
    from aiohttp import connector
    connector.DefaultResolver = _FixedResolver
except Exception as e:
    print(f"[DNS Fix] aiohttp patch failed: {e}")

# Patch 3: Set environment to prefer IPv4 (edge-tts works better with IPv4)
os.environ.setdefault("AIOHTTP_NO_EXTENSIONS", "1")
