import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

UMBRAL_HUMEDAD_BAJA = 45.0
UMBRAL_TEMP_AIRE_ALTA = 28.0
UMBRAL_TEMP_AIRE_BAJA = 26.0
UMBRAL_TEMP_SUELO_RIEGO = 24.0
DISTANCIA_MAX_AGUA_CM = 20.0

estado = {
    "tempAire": 29.5,
    "humAire": 58.0,
    "tempSuelo": 25.0,
    "distAgua": 12.0,
    "nivelOk": True,
    "modoAuto": True,
    "bombaOn": False,
    "ventOn": False,
    "luzOn": True,
    "alertas": []
}

def evaluar_logica():
    alertas = []
    estado["nivelOk"] = estado["distAgua"] <= DISTANCIA_MAX_AGUA_CM

    if not estado["nivelOk"]:
        estado["bombaOn"] = False
        alertas.append({
            "tipo": "critica",
            "texto": f"ALERTA AGUA: Nivel bajo ({estado['distAgua']:.1f} cm > {DISTANCIA_MAX_AGUA_CM:.0f} cm). Bomba bloqueada."
        })

    if estado["humAire"] < UMBRAL_HUMEDAD_BAJA:
        alertas.append({
            "tipo": "aviso",
            "texto": f"ALERTA HUMEDAD: Humedad baja ({estado['humAire']:.0f}% < {UMBRAL_HUMEDAD_BAJA:.0f}%)."
        })

    if estado["tempAire"] > UMBRAL_TEMP_AIRE_ALTA:
        alertas.append({
            "tipo": "aviso",
            "texto": f"ALERTA TEMPERATURA: Aire elevado ({estado['tempAire']:.1f} °C > {UMBRAL_TEMP_AIRE_ALTA:.1f} °C)."
        })

    if estado["modoAuto"]:
        if estado["tempAire"] > UMBRAL_TEMP_AIRE_ALTA:
            estado["ventOn"] = True
        elif estado["tempAire"] < UMBRAL_TEMP_AIRE_BAJA:
            estado["ventOn"] = False

        estado["bombaOn"] = estado["nivelOk"] and (estado["tempSuelo"] > UMBRAL_TEMP_SUELO_RIEGO)
        estado["luzOn"] = estado["tempAire"] <= UMBRAL_TEMP_AIRE_ALTA

        if estado["bombaOn"]:
            alertas.append({
                "tipo": "info",
                "texto": f"RIEGO ACTIVO: Suelo a {estado['tempSuelo']:.1f} °C con agua disponible ({estado['distAgua']:.1f} cm)."
            })
    else:
        if estado["bombaOn"] and estado["nivelOk"]:
            alertas.append({
                "tipo": "info",
                "texto": "BOMBA ON (MANUAL): Riego activado manualmente."
            })

    estado["alertas"] = alertas

class Handler(BaseHTTPRequestHandler):
    def _enviar_json(self, payload, code=200):
        cuerpo = json.dumps(payload,ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)

        if parsed.path == "/datos":
            evaluar_logica()
            self._enviar_json(estado)

        elif parsed.path == "/modo":
            estado["modoAuto"] = not estado["modoAuto"]
            evaluar_logica()
            self._enviar_json(estado)

        elif parsed.path == "/toggle":
            if not estado["modoAuto"]:
                c = qs.get("c", [""])[0]
                if c == "bomba" and estado["nivelOk"]:
                    estado["bombaOn"] = not estado["bombaOn"]
                elif c == "vent":
                    estado["ventOn"] = not estado["ventOn"]
                elif c == "luz":
                    estado["luzOn"] = not estado["luzOn"]
            evaluar_logica()
            self._enviar_json(estado)

        elif parsed.path == "/set":
            if "tempAire" in qs:
                estado["tempAire"] = float(qs["tempAire"][0])
            if "humAire" in qs:
                estado["humAire"] = float(qs["humAire"][0])
            if "tempSuelo" in qs:
                estado["tempSuelo"] = float(qs["tempSuelo"][0])
            if "distAgua" in qs:
                estado["distAgua"] = float(qs["distAgua"][0])
            if "bomba" in qs:
                val = qs["bomba"][0].lower() in ("1", "true", "on", "si")
                if val and estado["distAgua"] > DISTANCIA_MAX_AGUA_CM:
                    estado["bombaOn"] = False
                else:
                    estado["modoAuto"] = False
                    estado["bombaOn"] = val
            evaluar_logica()
            self._enviar_json(estado)

        else:
            self._enviar_json({"error": "ruta no encontrada"}, 404)

    def log_message(self, format, *args):
        pass

if __name__ == "__main__":
    evaluar_logica()
    print("Servidor ESP32 simulado en http://localhost:8080")
    print("Ejemplos:")
    print("  http://localhost:8080/set?tempAire=32&humAire=35&distAgua=25&bomba=1")
    HTTPServer(("127.0.0.1", 8080), Handler).serve_forever()