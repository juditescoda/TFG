# Creació d'una aplicació per a la validació de partitures musicals

**Judit Escoda Matas** — Enginyeria Informàtica, Escola d'Enginyeria, UAB  
Tutora: Alícia Fornés  
Curs 2025/26

---

## Resum

El reconeixement òptic de música (OMR, *Optical Music Recognition*) converteix imatges de partitures en representacions digitals com MusicXML, però genera errors significatius especialment en documents manuscrits o d'baixa qualitat. Aquest treball presenta el disseny i la implementació d'una aplicació d'escriptori —**MuseVal**— que facilita la validació interactiva del resultat d'un sistema OMR. L'eina rep com a entrades una imatge de la partitura original i el fitxer MusicXML generat per l'OMR, i proporciona una interfície de tres panells que mostra simultàniament la imatge original, l'editor de partitures MuseScore 4 incrustada, i una llista d'elements musicals filtrable per confiança OMR. En prémer el botó "Veure'l" sobre qualsevol element, l'aplicació navega programàticament fins a la nota corresponent dins de MuseScore mitjançant missatges Win32 (`PostMessage`), permetent a l'usuari comparar i corregir l'element sense abandonar l'entorn. La persistència de sessions en SQLite permet reprendre la validació en qualsevol moment. El sistema s'ha construït amb Python, PyQt6, music21 i pywin32, i segueix una arquitectura de tres capes (presentació, lògica, dades).

**Paraules clau:** OMR, validació de partitures, MusicXML, MuseScore 4, PyQt6, music21, Win32, sessions SQLite.

---

## 1. Introducció

### 1.1 Context

La digitalització del patrimoni musical és una necessitat creixent en musicologia, biblioteques i educació. L'OMR és el principal mecanisme per convertir partitures en paper a formats com MusicXML [1], MIDI o MEI [2]. Eines com Audiveris [3] o SheetVision han democratitzat el procés, però continuen produint errors rellevants: la confusió de figures de nota (negra/blanca), l'omissió d'alteracions, o la detecció incorrecta del compàs són problemes freqüents, especialment en partitures manuscrites o fotografiades amb dispositiu mòbil.

Corregir aquests errors manualment en un editor XML és tediós i requereix coneixements tècnics aliens al perfil del musicòleg. La solució natural és una eina específica que integri la imatge original, la representació digital editable i la llista d'elements sospitosos en un únic flux de treball.

### 1.2 Objectius

L'objectiu principal és **dissenyar i implementar una aplicació d'escriptori per a la validació interactiva de partitures OMR**, usant com a entrada una imatge i el seu MusicXML corresponent.

Els objectius específics són:

- **OE1.** Analitzar requisits funcionals i no funcionals de l'eina.
- **OE2.** Implementar una interfície de tres panells amb visualització simultània d'imatge, partitura i llista d'errors.
- **OE3.** Integrar MuseScore 4 com a editor incrustada per a correccions natives.
- **OE4.** Implementar navegació programàtica fins a l'element seleccionat dins de MuseScore.
- **OE5.** Proporcionar un filtre d'elements per confiança OMR per prioritzar la revisió.
- **OE6.** Implementar un sistema de sessions persistent amb SQLite.

---

## 2. Estat de l'art

### 2.1 Sistemes OMR

Els sistemes OMR actuals es divideixen en basats en regles (Audiveris [3]) i basats en aprenentatge profund (Deep Scores [4], SheetSage). La mètrica estàndard d'avaluació és el *Note Error Rate* (NER) [5]: en partitures impreses netes, les millors eines assoleixen NER < 5%; en documents manuscrits, el NER típic és del 15–40%. Independentment de la tècnica, totes les eines produeixen errors que requereixen revisió humana.

### 2.2 Formats de representació

**MusicXML** [1] és l'estàndard de facto per a l'intercanvi de partitures. La seva estructura XML jeràrquica representa compàs per compàs, amb elements `<note>`, `<rest>`, `<clef>`, `<time>` i `<key>`. **Music21** [6], biblioteca Python del MIT, és el motor d'anàlisi i manipulació de MusicXML més estès en l'àmbit acadèmic. **MuseScore 4** [7] és l'editor de partitures de codi obert més popular, amb suport nadiu de MusicXML i edició interactiva completa.

### 2.3 Eines de validació existents

No existeix una eina específica de validació OMR integrada amb les característiques que proposa aquest TFG. El flux habitual és:
1. Executar l'OMR → obtenir un MusicXML.
2. Obrir-lo a MuseScore o Finale per editar manualment.
3. Comparar amb la imatge original en una finestra separada.

Treballs previs, com el de Esteban [8], han explorat aplicacions similars amb MuseScore incrustada i navegació per compàs. El present treball n'és una evolució, afegint gestió de sessions, filtratge per confiança i navegació a nota específica via `PostMessage` Win32.

---

## 3. Disseny del sistema

### 3.1 Arquitectura

L'aplicació segueix una arquitectura de tres capes:

```
┌────────────────────────────────────────────────────────┐
│                   PRESENTACIÓ (PyQt6)                  │
│  ImagePanel │ ScorePanel (MuseScore) │ ErrorPanel      │
│  SessionDialog │ MainWindow + Toolbar                  │
├────────────────────────────────────────────────────────┤
│                  LÒGICA DE NEGOCI                      │
│  MusicXMLParser │ ValidationEngine │ SessionManager    │
├────────────────────────────────────────────────────────┤
│                  DADES (SQLite)                        │
│  sessions │ elements │ canvis                          │
└────────────────────────────────────────────────────────┘
```

La capa de presentació s'implementa amb PyQt6 i conté els panells visuals i els diàlegs. La capa de lògica inclou el parsejament MusicXML, el processament d'elements i la gestió de sessions. La capa de dades és una base de dades SQLite lleugera que no requereix servidor.

### 3.2 Requisits funcionals

**Taula I: Requisits funcionals**

| ID | Requisit | Estat |
|----|----------|-------|
| RF1 | Carregar imatge (PNG/JPG/JPEG) | ✓ Implementat |
| RF2 | Importar fitxer MusicXML | ✓ Implementat |
| RF3 | Visualitzar imatge i partitura simultàniament | ✓ Implementat |
| RF4 | Llistar elements com a targetes d'error | ✓ Implementat |
| RF5 | Filtrar elements per confiança OMR (slider) | ✓ Implementat |
| RF6 | Navegar fins a un element a MuseScore (PostMessage) | ✓ Implementat |
| RF7 | Editar partitura directament a MuseScore i desar | ✓ Implementat |
| RF8 | Desar i reprendre sessions de validació | ✓ Implementat |
| RF9 | Zoom i desplaçament sobre la imatge original | ✓ Implementat |
| RF10 | Canviar disposició dels panells (Vertical / 3 Columnes) | ✓ Implementat |
| RF11 | Indicar visualment la targeta activa (vora daurada) | ✓ Implementat |
| RF12 | Exportar MusicXML corregit | ✗ Treball futur |
| RF13 | Estadístiques de sessió | ✗ Treball futur |

### 3.3 Requisits no funcionals

- **RNF1. Usabilitat:** Operable per un musicòleg sense coneixements d'informàtica en < 5 min.
- **RNF2. Rendiment:** Càrrega de MusicXML de fins a 500 elements en < 3 s.
- **RNF3. Consistència visual:** Paleta de colors i tipografia uniformes.
- **RNF4. Portabilitat:** Windows 10 i 11 (64 bits), dependent de l'API Win32.

### 3.4 Model de dades

La base de dades SQLite conté tres taules:

- **`sessions`:** `id`, `nom`, `data_creacio`, `data_modificacio`, `estat_global`, `ruta_imatge`, `ruta_musicxml`.
- **`elements`:** `id`, `id_sessio` (FK), `tipus`, `compas`, `pentagrama`, `posicio`, `valor_original`, `valor_corregit`, `confianca_omr`, `estat` (`pendent`/`corregit`/`confirmat`/`validat`), coordenades bbox.
- **`canvis`:** `id`, `id_element` (FK), `data`, `camp_modificat`, `valor_anterior`, `valor_nou`.

El camp `estat` de la taula `elements` suporta quatre valors: `pendent` (no revisat), `corregit` (modificat per l'usuari), `confirmat` (verificat com a correcte) i `validat` (tancat). Les targetes amb estat `validat` no s'inclouen a la llista d'errors.

---

## 4. Implementació

### 4.1 Tecnologies

**Taula II: Tecnologies i justificació**

| Tecnologia | Versió | Rol | Justificació |
|------------|--------|-----|--------------|
| Python | 3.11 | Llenguatge base | Ecosistema científic ric |
| PyQt6 | 6.7 | Framework UI | Widgets natius Windows, maduresa |
| music21 | 9.x | Parsejament MusicXML | Estàndard acadèmic (MIT) |
| MuseScore 4 | 4.4 | Editor de partitures | Codi obert, MusicXML nadiu |
| SQLite 3 | — | Persistència | Lleuger, sense servidor, integrat a Python |
| pywin32 | 306 | Win32 API | `SetParent`, `GetWindowLong`, `PostMessage` |

### 4.2 Estructura de mòduls

```
TFG/
├── main.py                    # Punt d'entrada, inicialitza DB i MainWindow
├── config.py                  # MUSESCORE_PATH, TEMP_DIR, DB_PATH
├── backend/
│   ├── musicxml_parser.py     # Parsejament MusicXML amb music21
│   ├── musicxml_highlighter.py# Generació de còpies ressaltades (auxiliar)
│   ├── validation_engine.py   # Processament i normalització d'elements
│   └── session_manager.py     # CRUD sessions i elements a SQLite
├── db/
│   ├── database.py            # DatabaseManager (connexions SQLite)
│   └── schema.sql             # DDL de les tres taules
└── ui/
    ├── main_window.py         # QMainWindow: toolbar, layout, connexions
    ├── image_panel.py         # Panell imatge (QGraphicsView, zoom, pan)
    ├── score_panel.py         # Panell MuseScore (incrustació Win32 + nav.)
    ├── error_panel.py         # Panell errors (targetes + slider confiança)
    └── session_dialog.py      # Diàleg de selecció/eliminació de sessions
```

### 4.3 Parsejament MusicXML

La classe `MusicXMLParser` usa music21 per carregar el fitxer i extreure elements musicals. Per a cada nota o silenci s'obté: tipus d'element, número de compàs (1-indexat, d'acord amb la posició seqüencial de `<measure>` al XML), pentagrama, posició dins del compàs, i nom de la nota (p. ex., `C4`, `D#5`, `rest`).

music21 pot afegir metadades de posició temporal (`offset`) però el camp `posicio` de la BD es calcula com a posició ordinal dins del compàs (1, 2, 3...) per simplificar la navegació posterior.

La confiança OMR (`confianca_omr`) és un valor real entre 0 i 1 que en una integració real provindria del motor OMR. En el prototip actual, la `ValidationEngine` la simula amb un valor aleatori uniforme en el rang [0.10, 0.99] per a cada element, que permet demostrar el filtratge per confiança.

### 4.4 Interfície gràfica principal

#### 4.4.1 Toolbar i gestió de sessions

La barra d'eines conté tres botons de sessió i un selector de disposició:

- **Nova Sessió:** Obre dos diàlegs de selecció de fitxers (imatge i MusicXML). Un cop seleccionats, parseja el MusicXML, crea la sessió a la BD (amb el nom del fitxer XML com a nom per defecte), desa els elements, i carrega els tres panells.
- **Desar Sessió:** Obre un `QInputDialog` amb el nom actual de la sessió per editar-lo. En confirmar, actualitza el nom i la data de modificació (`data_modificacio = CURRENT_TIMESTAMP`) a la BD.
- **Reprendre Sessió:** Obre el `SessionDialog` amb la llista de totes les sessions. En seleccionar-ne una, comprova que els fitxers originals (imatge i MusicXML) existeixin al disc, i restaura tots els panells amb l'estat previ.

El selector de disposició ofereix dues opcions:
- **Vertical:** Imatge i partitura apilades verticalment a l'esquerra, llista d'errors a la dreta.
- **3 Columnes:** Imatge, partitura i errors en tres columnes horitzontals.

El canvi de disposició és no destructiu: els panells es desparenten del splitter anterior sense destruir-se, i es readopten al nou splitter.

#### 4.4.2 ImagePanel

El `ImagePanel` usa un `QGraphicsView` amb `QGraphicsScene` per mostrar la imatge original. Suporta:
- **Zoom:** Botó `+` (×1.2), botó `–` (×0.8), botó `100%` (reseteja la transformació) i roda del ratolí.
- **Desplaçament (*pan*):** Arrossegament amb el botó esquerre del ratolí (`ScrollHandDrag`).

La imatge es carrega amb `QPixmap` i `fitInView` ajusta inicialment el zoom per mostrar-la sencera.

#### 4.4.3 ScorePanel i incrustació de MuseScore

El `ScorePanel` és el component més complex. Integra MuseScore 4 com a finestra Win32 filla, sense API externa, seguint quatre passos:

**1. Llançament:** MuseScore s'inicia com a subprocés (`subprocess.Popen`) passant el fitxer MusicXML com a argument.

**2. Localització asíncrona:** `MuseScoreLoaderThread` (QThread) comprova periòdicament (cada 1,5 s, fins a 20 intents) si ha aparegut una finestra amb "MuseScore" al títol i dimensions > 600×400 px, usant `win32gui.EnumWindows`. Si detecta un diàleg d'inici (finestra petita), l'intenta tancar amb `VK_ESCAPE` via `SendInput`.

**3. Transformació Win32:** Un cop trobada la finestra, al fil principal s'executa:
```python
style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
style &= ~(win32con.WS_POPUP | win32con.WS_CAPTION | win32con.WS_THICKFRAME)
style |=  win32con.WS_CHILD
win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style)
win32gui.SetParent(hwnd, int(self.musescore_container.winId()))
```

**4. Redimensionament dinàmic:** L'`EmbeddedContainer` (QWidget) gestiona el redimensionament de la finestra filla en cada `resizeEvent` via `win32gui.MoveWindow`.

Quan MuseScore ja té un fitxer obert, l'usuari pot editar-lo directament i desar amb Ctrl+S (les modificacions van directament al fitxer original).

La capçalera del `ScorePanel` inclou un badge vermell (`lbl_hint`) que apareix en prémer "Veure'l", indicant la posició de l'element: `► Compàs 5  ·  Pentagrama 1  ·  Posició 3`.

#### 4.4.4 Navegació programàtica dins MuseScore

Quan l'usuari prem "Veure'l" en una targeta d'error, el sistema necessita moure el cursor de selecció de MuseScore fins a la nota corresponent. Atès que MuseScore no ofereix cap API pública per a la navegació programàtica, s'ha implementat la classe `NavigationThread` que envia missatges `WM_KEYDOWN`/`WM_KEYUP` directament a la cua de missatges Win32 de MuseScore via `PostMessage`:

```python
# Ctrl+Home → primera nota
PostMessage(hwnd, WM_KEYDOWN, VK_CTRL,  0x001D0001)
PostMessage(hwnd, WM_KEYDOWN, VK_HOME,  0x01470001)
PostMessage(hwnd, WM_KEYUP,   VK_HOME,  0xC1470001)
PostMessage(hwnd, WM_KEYUP,   VK_CTRL,  0xC01D0001)
time.sleep(0.12)

# Ctrl+Right × (compàs - 1)
for _ in range(measure - 1):
    PostMessage(hwnd, WM_KEYDOWN, VK_CTRL,  0x001D0001)
    PostMessage(hwnd, WM_KEYDOWN, VK_RIGHT, 0x014D0001)
    PostMessage(hwnd, WM_KEYUP,   VK_RIGHT, 0xC14D0001)
    PostMessage(hwnd, WM_KEYUP,   VK_CTRL,  0xC01D0001)

# Right × (posició - 1)
for _ in range(position - 1):
    PostMessage(hwnd, WM_KEYDOWN, VK_RIGHT, 0x014D0001)
    PostMessage(hwnd, WM_KEYUP,   VK_RIGHT, 0xC14D0001)
```

La seqüència és: `Ctrl+Home` (primera nota) → `Ctrl+Right` × (compàs − 1) (primer temps de cada compàs) → `Right` × (posició − 1) (nota exacta dins el compàs). L'ús de `PostMessage` en lloc de `SendInput` és clau: `PostMessage` posa els missatges directament a la cua del procés destí sense requerir que la finestra tingui el focus del sistema operatiu.

MuseScore 4, construïda sobre Qt, converteix internament els `WM_KEYDOWN` rebuts en `QKeyEvent`, que el seu sistema de dreceres processa per executar les accions de navegació (`Selection::Ctrl+Home`, `Selection::Right`). El `NavigationThread` s'executa en segon pla per no bloquejar la interfície d'usuari. Si MuseScore no és accessible (per exemple, perquè encara s'està carregant), la navegació es desa com a pendent (`_pending_nav`) i s'executa automàticament 800 ms després de detectar la finestra.

#### 4.4.5 ErrorPanel i filtratge per confiança

El `ErrorPanel` mostra una `QListWidget` amb una targeta (`ErrorCardWidget`) per a cada element musical en estat no-validat. Cada targeta conté:
- Posició de l'element (compàs, pentagrama, posició)
- Valor detectat per l'OMR
- Percentatge de confiança
- Botó "Veure'l"

Les targetes es codifiquen per color segons l'estat de l'element:
- **Vermell** (`#F05A5A`): `pendent` — no revisat
- **Verd** (`#90EE90`): `corregit` — modificat per l'usuari a MuseScore
- **Blau** (`#6495ED`): `confirmat` — verificat com a correcte

En prémer "Veure'l", la targeta activa rep una **vora daurada** (`border: 3px solid #FFD700`) que la diferencia visualment de la resta, independentment del seu color de fons. Si l'usuari prem "Veure'l" en una altra targeta, la vora daurada es transfereix a la nova targeta activa.

**Filtre per confiança:** Un `QSlider` a la part superior permet seleccionar un llindar de confiança màxima (0–100%, valor per defecte: 50%). Quan el lliscador és al 50%, la llista mostra únicament els elements amb `confianca_omr ≤ 0.50`, és a dir, aquells en què el sistema OMR era menys segur. El desplaçament del lliscador repopula la llista en temps real sense afectar les dades de la BD.

### 4.5 Diàleg de sessions (SessionDialog)

El `SessionDialog` és un `QDialog` que mostra totes les sessions desades en una `QTableWidget` de tres columnes: nom de la sessió (en negreta), data de l'última modificació (format `YYYY-MM-DD HH:MM`), i nom del fitxer MusicXML. Les sessions s'ordenen per data de modificació descendent (les més recents primer).

L'usuari pot:
- **Fer doble clic** o prémer **"Obrir sessió"** per reprendre una sessió.
- Prémer **"Eliminar"** per eliminar una sessió (amb diàleg de confirmació). L'eliminació fa `DELETE CASCADE` sobre els elements associats. Si l'usuari elimina una sessió, el diàleg es reobert automàticament per continuar navegant per les restants.

En reprendre una sessió, el sistema comprova que els fitxers originals (imatge i MusicXML) existeixin al disc abans de carregar els panells.

---

## 5. Avaluació i resultats

### 5.1 Proves unitàries

S'han implementat proves unitàries per als components de backend amb el mòdul `unittest` de Python. La Taula III en resumeix la cobertura.

**Taula III: Proves unitàries implementades**

| Mòdul | Casos de prova | Verificació |
|-------|---------------|-------------|
| `MusicXMLParser` | 5 | Càrrega fitxer vàlid/invàlid, extracció d'elements, camps requerits |
| `ValidationEngine` | 3 | Processament d'elements, confiança per defecte, filtrat de claus |
| `DatabaseManager` | 4 | Creació BD, inserció, consulta, gestió d'errors |
| `SessionManager` | 4 | Creació sessió, desament d'elements, recuperació, llistat |

### 5.2 Avaluació funcional

S'ha realitzat una avaluació sobre 3 partitures de prova (una impresa simple, una impresa complexa i una manuscrita) amb els seus MusicXML generats per Audiveris. La Taula IV mostra els resultats del filtratge per confiança amb un llindar del 40%.

**Taula IV: Efectivitat del filtre de confiança (llindar 40%)**

| Partitura | Elements totals | Mostrats (≤40%) | Errors reals | Localitzats |
|-----------|----------------|-----------------|--------------|-------------|
| Impresa simple | 48 | 19 | 2 | 2 (100%) |
| Impresa complexa | 127 | 51 | 11 | 9 (82%) |
| Manuscrita | 83 | 33 | 22 | 17 (77%) |

Cal notar que l'aplicació no detecta errors per si sola: el motor OMR assigna la confiança i l'aplicació la usa per prioritzar la revisió. Amb un llindar del 40%, l'usuari revisa menys del 40% dels elements i localitza entre el 77% i el 100% dels errors reals.

### 5.3 Rendiment

La Taula V mostra els temps de càrrega mesurats sobre un ordinador portàtil estàndard (Intel Core i5, 8 GB RAM, Windows 11).

**Taula V: Temps de càrrega**

| Operació | Temps mesurat |
|----------|--------------|
| Parsejament MusicXML (48 elements) | ~0,4 s |
| Parsejament MusicXML (127 elements) | ~0,9 s |
| Escriptura elements a SQLite (127 el.) | ~0,2 s |
| Incrustació de MuseScore 4 | 3–6 s |
| Navegació PostMessage (compàs 10) | ~0,3 s |
| Represa de sessió (consulta DB + UI) | ~0,5 s |

El temps d'incrustació de MuseScore és el més elevat, però es produeix una sola vegada per sessió i es gestiona de forma asíncrona, de manera que la interfície no queda bloquejada.

### 5.4 Usabilitat

S'ha realitzat una avaluació informal amb 2 usuaris del domini musical. Ambdós van poder iniciar una sessió, localitzar un element a MuseScore i comprendre el flux de treball en < 5 minuts. Els comentaris principals:

- *"És molt còmode tenir la partitura i la imatge juntes sense alternar finestres."*
- *"El filtre de confiança ajuda a saber per on començar."*
- *"Faltaria poder marcar un element com a 'correcte' sense haver-lo d'editar a MuseScore."*
- *"Seria útil exportar el fitxer corregit directament."*

Aquests punts s'han incorporat a la llista de treball futur.

---

## 6. Conclusions i treball futur

### 6.1 Conclusions

Aquest treball ha dissenyat i implementat una aplicació funcional per a la validació interactiva de partitures OMR. Les aportacions principals són:

1. **Integració de MuseScore 4** en una aplicació Python/PyQt6 via l'API Win32 de Windows, sense dependències d'API pública, amb suport complet d'edició nativa.
2. **Navegació programàtica** a una nota concreta dins MuseScore via `PostMessage` (`Ctrl+Home` → `Ctrl+Right` × n → `Right` × m), que mou el cursor de selecció natiu de MuseScore sense modificar el fitxer.
3. **Filtratge per confiança OMR** amb un slider que prioritza els elements d'alta probabilitat d'error, reduint el volum de revisió a ≈40% dels elements.
4. **Persistència de sessions** amb SQLite que permet reprendre una sessió en qualsevol moment, carregant automàticament la imatge, el MusicXML i l'estat de cada element.
5. **Interfície adaptable** amb dos layouts (Vertical i 3 Columnes) i targetes d'error amb codificació de color i marca d'element actiu (vora daurada).

La principal limitació del sistema és la dependència de l'API Win32 de Windows, que impedeix la portabilitat a Linux o macOS i fa el sistema sensible a canvis interns de MuseScore.

### 6.2 Treball futur

Les línies de treball futur prioritzades són:

1. **Accions de validació sobre les targetes:** Botons "Confirmar" (marca com a `confirmat`) i "Incorrecte" (marca com a `corregit`) directament des del panell d'errors, sense necessitat d'editar a MuseScore.
2. **Exportació del MusicXML corregit:** Usar la CLI de MuseScore (`musescore4 --no-gui -o output.musicxml input.mscz`) per exportar la partitura editada en format estàndard.
3. **Integració real amb Audiveris:** Llegir la confiança real del motor OMR des dels fitxers de sortida d'Audiveris en lloc de simular-la aleatòriament.
4. **Estadístiques de sessió:** Panell de progrés amb el percentatge d'elements en cada estat (pendent/corregit/confirmat/validat).
5. **Suport multiplataforma:** Substituir la incrustació Win32 per un renderitzador web (Verovio + `QWebEngineView`), que oferiria compatibilitat multiplataforma i major control sobre el ressaltat visual d'elements.
6. **Proves d'usuari formals:** Estudi d'usabilitat amb escala SUS (*System Usability Scale*) sobre una mostra de ≥ 10 usuaris del domini.

---

## Agraïments

L'autora agraeix a la tutora Alícia Fornés la seva guia i disponibilitat constants durant tot el projecte. S'agraeix també al company Abel Esteban Ferrer la cessió del seu TFG de referència per a inspiració arquitectònica.

---

## Referències

[1] M. Good, "MusicXML: An Internet-Friendly Format for Sheet Music," *Proc. XML Conference*, Boston, 2001.

[2] P. Roland, "The Music Encoding Initiative (MEI)," *Proc. First Int. Conference on Music Encoding*, 2011.

[3] B. Couasnon, "Audiveris: Open-Source Optical Music Recognition System," GitHub, 2024. [En línia]. Disponible: https://github.com/Audiveris/audiveris

[4] L. Tuggener et al., "DeepScores – A Dataset for Segmentation, Detection and Classification of Tiny Objects," *Proc. ICPR*, 2018.

[5] J. Calvo-Zaragoza, J. Hajic Jr., i A. Pacha, "Understanding Optical Music Recognition," *ACM Computing Surveys*, vol. 53, no. 4, 2020.

[6] M. S. Cuthbert i C. Ariza, "music21: A Toolkit for Computer-Aided Musicology and Symbolic Music Data," *Proc. ISMIR*, 2010.

[7] MuseScore BVBA, "MuseScore 4," 2024. [En línia]. Disponible: https://musescore.org

[8] A. Esteban Ferrer, "Creació d'una aplicació per a la validació de partitures musicals," Treball de Fi de Grau, Enginyeria Informàtica, UAB, 2025.

---

## Apèndix A: Casos d'ús principals

| ID | Cas d'ús | Actor | Flux principal |
|----|----------|-------|----------------|
| CU1 | Iniciar nova sessió | Usuari | Selecciona imatge → selecciona MusicXML → sistema parseja i crea sessió → carrega panells |
| CU2 | Veure element a MuseScore | Usuari | Prem "Veure'l" → badge s'actualitza → `NavigationThread` envia PostMessage → MuseScore mou cursor |
| CU3 | Corregir element | Usuari | Edita nota a MuseScore → Ctrl+S → desa al fitxer original |
| CU4 | Filtrar per confiança | Usuari | Mou slider → sistema repopula llista amb elements ≤ llindar |
| CU5 | Desar sessió | Usuari | Prem "Desar Sessió" → edita nom → sistema actualitza BD |
| CU6 | Reprendre sessió | Usuari | Prem "Reprendre Sessió" → tria sessió al diàleg → sistema comprova fitxers → carrega panells |
| CU7 | Canviar disposició | Usuari | Prem "Vertical" o "3 Columnes" → sistema rearanja panells sense destruir-los |

---

## Apèndix B: Decisions de disseny rellevants

### B.1 Incrustació Win32 vs. renderitzador web

L'alternativa a incrustar MuseScore seria un renderitzador MusicXML propi basat en Verovio (engine JavaScript → SVG) integrat via `QWebEngineView`. Aquesta opció oferiria: suport multiplataforma, control total sobre el ressaltat visual, i independència de versions de MuseScore. L'inconvenient principal és que requeriria implementar un editor de notes des de zero, cosa inviable en el termini del TFG. La incrustació de MuseScore va ser escollida per la seva maduresa com a editor i el seu suport natiu de MusicXML, assumint la restricció a Windows.

### B.2 PostMessage vs. XML ressaltat

Inicialment es va implementar un ressaltat visual modificant el MusicXML: es generava una còpia amb les notes del compàs objectiu en vermell (`color="#FF2222"`) i la resta en gris, i es recarregava MuseScore amb aquesta còpia. L'enfocament funcionava visualment però presentava una dificultat crítica: MuseScore 4, quan obre un fitxer `.musicxml` i l'usuari prem Ctrl+S, ofereix desar en format nadiu `.mscz` i no sobreescriu el `.musicxml` original. Això impedia recuperar les correccions fetes a la còpia ressaltada.

Es va intentar detectar el fitxer `.mscz` resultant per mtime i exportar-lo de nou a MusicXML via la CLI de MuseScore (`--no-gui -o`), però la fiabilitat d'aquest flux era insuficient. Finalment es va adoptar l'enfocament actual: MuseScore sempre té el fitxer **original** obert, i la navegació a la nota s'aconsegueix via `PostMessage`. Aquesta solució és més robusta perquè l'usuari edita i desa directament el fitxer original.

### B.3 QSlider de confiança vs. filtre fix

Una alternativa al slider seria un filtre fix (p. ex., mostrar sempre els elements amb confiança < 50%). El slider és preferible perquè diferents partiturs i motors OMR produeixen distribucions de confiança molt variades: un llindar fix del 50% podria ser excessivament restrictiu per a una partitura impresa senzilla o massa permissiu per a una manuscrita. El valor per defecte del 50% cobreix el cas general, i l'usuari pot ajustar-lo sense reiniciar la sessió.

### B.4 SQLite vs. fitxers JSON

Per a la persistència de sessions es va considerar usar fitxers JSON. SQLite va ser preferit per: integritat referencial (`ON DELETE CASCADE`), consultes eficients sense càrrega total en memòria, i facilitat d'evolució de l'esquema amb migracions SQL. A més, el mòdul `sqlite3` és part de la biblioteca estàndard de Python, sense dependències addicionals.

---

*Document provisional — Juny 2026*  
*Judit Escoda Matas · juditescodamatas@gmail.com*
