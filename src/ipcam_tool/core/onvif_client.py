from onvif import ONVIFDevice

def get_rtsp_url(ip: str, port: int = 8000, user: str = "admin", pwd: str = "admin") -> str:
    """
    Versucht die RTSP URL via ONVIF abzufragen.
    Hinweis: erfordert das Paket 'onvif-zeep'.
    """
    try:
        # Initialisierung des Geräts
        mycam = ONVIFDevice(ip, port, user, pwd)

        # Media Service erstellen
        media = mycam.create_media_service()

        # Profile abrufen (HD, SD, etc.)
        profiles = media.GetProfiles()
        if not profiles:
            return None

        # Den ersten verfügbaren Stream-Token nehmen
        token = profiles[0].token

        # Stream-Setup definieren
        stream_setup = {
            'Stream': 'RTP-Unicast',
            'Transport': {'Protocol': 'RTSP'}
        }

        # URI abfragen
        url_obj = media.GetStreamUri({'StreamSetup': stream_setup, 'ProfileToken': token})
        return url_obj.Uri
    except Exception as e:
        print(f"ONVIF discovery failed for {ip}:{port} -> {e}")
        return None
