# thermOCode Portale IoT Casa

Portale locale di test per thermOCode.

Il portale si collega al broker MQTT locale e visualizza lo stato pubblicato dal P4. I comandi vengono inviati sui topic `thermocode/2101/cmd/...` e il P4 pubblica lo stato su `thermocode/2101/...`.

## Requisiti

- Python 3
- Mosquitto installato in locale
- Broker MQTT attivo su `127.0.0.1:1883`

Su macOS con Homebrew:

```sh
brew install mosquitto
brew services start mosquitto
```

## Avvio

```sh
python3 server.py
```

Poi apri:

```text
http://127.0.0.1:8088/
```

## Note

- Il portale e il P4 usano il prefisso MQTT `thermocode/#`.
- In questa fase il portale e' un viewer/controller locale, pensato per testare UX e reattivita'.
- La parte remota/cloud verra' separata in una fase successiva.

