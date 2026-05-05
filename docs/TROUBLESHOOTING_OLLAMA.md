# Ollama Troubleshooting Guide

Dieser Leitfaden hilft Ihnen, häufige Probleme mit Ollama zu lösen, insbesondere wenn Sie die Fehlermeldung "❌ Generation failed: Received empty response from LLM" erhalten.

## 🔍 Häufige Probleme und Lösungen

### Problem 1: "Received empty response from LLM"

**Symptom:** Ollama gibt leere Antworten zurück, egal was Sie versuchen.

**Mögliche Ursachen und Lösungen:**

#### 1.1 Modell nicht heruntergeladen

**Diagnose:**
```bash
ollama list
```

**Lösung:**
Wenn Ihr Modell (z.B. `llama3.2`) nicht in der Liste erscheint:
```bash
ollama pull llama3.2
```

Für größere Modelle mit mehr Kontext:
```bash
ollama pull llama3.2:3b
# oder
ollama pull qwen2.5:7b
```

#### 1.2 Ollama-Server läuft nicht

**Diagnose:**
```bash
curl http://localhost:11434/api/tags
```

Wenn Sie einen Verbindungsfehler erhalten, läuft Ollama nicht.

**Lösung:**
```bash
ollama serve
```

Oder starten Sie Ollama über Ihre Desktop-Anwendung.

#### 1.3 Falscher Port oder URL

**Diagnose:**
Überprüfen Sie Ihre `config.yaml`:
```yaml
llm:
  base_url: "http://localhost:11434/v1"  # Muss /v1 am Ende haben!
  model: "llama3.2"
  api_key: "ollama"  # Beliebiger Wert, wird ignoriert
```

**Lösung:**
- Stellen Sie sicher, dass die URL `http://localhost:11434/v1` lautet (mit `/v1`)
- Bei Docker: Verwenden Sie `http://host.docker.internal:11434/v1` (Mac/Windows) oder die Host-IP (Linux)

#### 1.4 Kontext-Länge überschritten

**Symptom:** Funktioniert bei wenigen Szenen, schlägt bei vielen fehl.

**Lösung:**
- Reduzieren Sie die Anzahl der Szenen (z.B. von 10 auf 5)
- Verwenden Sie ein größeres Modell:
  ```bash
  ollama pull llama3.2:3b  # Statt llama3.2:1b
  ```
- Oder verwenden Sie ein Modell mit größerem Kontext:
  ```bash
  ollama pull qwen2.5:7b
  ```

#### 1.5 Ollama-Server überlastet

**Symptom:** Funktioniert manchmal, manchmal nicht.

**Lösung:**
```bash
# Ollama neu starten
pkill ollama
ollama serve
```

Oder:
- Schließen Sie andere Anwendungen, die Ollama verwenden
- Warten Sie, bis laufende Generierungen abgeschlossen sind

### Problem 2: Sehr langsame Generierung

**Ursache:** Modell ist zu groß für Ihre Hardware.

**Lösung:**
Verwenden Sie ein kleineres Modell:
```bash
ollama pull llama3.2:1b  # Sehr schnell, weniger genau
ollama pull qwen2.5:3b   # Guter Kompromiss
```

Aktualisieren Sie `config.yaml`:
```yaml
llm:
  model: "llama3.2:1b"
```

### Problem 3: "Model not found" Fehler

**Lösung:**
```bash
# Verfügbare Modelle anzeigen
ollama list

# Gewünschtes Modell herunterladen
ollama pull llama3.2

# Oder ein anderes empfohlenes Modell
ollama pull qwen2.5:3b
```

## 🎯 Empfohlene Ollama-Modelle für Pixelle-Video

### Für schnelle Generierung (weniger RAM):
```bash
ollama pull llama3.2:1b      # ~1GB RAM, sehr schnell
ollama pull qwen2.5:3b       # ~2GB RAM, gute Qualität
```

### Für beste Qualität (mehr RAM):
```bash
ollama pull llama3.2:3b      # ~3GB RAM, ausgewogen
ollama pull qwen2.5:7b       # ~5GB RAM, sehr gut
ollama pull llama3.1:8b      # ~8GB RAM, exzellent
```

## 🔧 Erweiterte Diagnose

### Ollama-Verbindung testen

```bash
# Server-Status prüfen
curl http://localhost:11434/api/tags

# Modell-Liste abrufen
curl http://localhost:11434/api/tags | jq '.models[].name'

# Test-Generierung
curl http://localhost:11434/api/generate -d '{
  "model": "llama3.2",
  "prompt": "Hello, world!",
  "stream": false
}'
```

### Logs überprüfen

Pixelle-Video zeigt jetzt detaillierte Diagnose-Informationen in den Logs:

```bash
# Starten Sie die Anwendung und suchen Sie nach:
# - "Running Ollama diagnostics..."
# - "Empty response from LLM"
# - Vorschläge zur Fehlerbehebung
```

## 📝 Konfigurationsbeispiele

### Minimale Konfiguration (Ollama lokal):
```yaml
llm:
  base_url: "http://localhost:11434/v1"
  model: "llama3.2"
  api_key: "ollama"
```

### Docker-Konfiguration (Mac/Windows):
```yaml
llm:
  base_url: "http://host.docker.internal:11434/v1"
  model: "llama3.2"
  api_key: "ollama"
```

### Docker-Konfiguration (Linux):
```yaml
llm:
  base_url: "http://192.168.1.100:11434/v1"  # Ihre Host-IP
  model: "llama3.2"
  api_key: "ollama"
```

## 🆘 Weitere Hilfe

Wenn das Problem weiterhin besteht:

1. **Überprüfen Sie die Logs** - Pixelle-Video zeigt jetzt detaillierte Diagnose-Informationen
2. **Testen Sie mit einem einfachen Prompt** - Verwenden Sie weniger Szenen (z.B. 3 statt 10)
3. **Versuchen Sie ein anderes Modell** - Manche Modelle funktionieren besser als andere
4. **Stellen Sie sicher, dass Ollama aktuell ist**:
   ```bash
   ollama --version
   # Aktualisieren falls nötig
   ```

## 🎉 Neue Features (v2.0)

Pixelle-Video hat jetzt einen **verbesserten Error-Handler** mit:

- ✅ **Automatische Diagnose** - Erkennt Ollama-Probleme automatisch
- ✅ **Hilfreiche Fehlermeldungen** - Zeigt konkrete Lösungsvorschläge
- ✅ **Retry-Logik** - Versucht automatisch mehrmals bei temporären Fehlern
- ✅ **Detailliertes Logging** - Bessere Debug-Informationen

Die Fehlermeldungen enthalten jetzt:
- Genaue Ursache des Problems
- Schritt-für-Schritt-Lösungen
- Verfügbare Modelle (falls zutreffend)
- Konkrete Befehle zum Beheben

## 📚 Weiterführende Ressourcen

- [Ollama Dokumentation](https://ollama.com/docs)
- [Ollama Modell-Bibliothek](https://ollama.com/library)
- [Pixelle-Video GitHub](https://github.com/marexxxxxxx/Pixelle-Video)
