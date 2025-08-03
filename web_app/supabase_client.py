import os
from supabase import create_client, Client

# Asegúrate de que estas variables de entorno estén configuradas
# Por ejemplo, en un archivo .env o directamente en tu entorno de despliegue
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://oesdwwzdmayisoinkleh.supabase.co")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im9lc2R3d3pkbWF5aXNvaW5rbGVoIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTQyNTU3NzUsImV4cCI6MjA2OTgzMTc3NX0.Gq0sLsrEwvUF2MKRG4efLa2-1spoHjgOjcij88Ar2Ps")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)