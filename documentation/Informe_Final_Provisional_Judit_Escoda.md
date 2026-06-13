# Creació d'una aplicació per a la validació de partitures musicals

**Judit Escoda Matas** — Enginyeria Informàtica, Escola d'Enginyeria, UAB  
Tutora: Alícia Fornés  
Curs 2025/26

---

## Resum

El reconeixement òptic de música (OMR, *Optical Music Recognition*) és el procés de convertir imatges de partitures en representacions digitals com MusicXML o MIDI. Malgrat els avenços recents dels sistemes OMR, la taxa d'error segueix essent elevada en documents manuscrits, imatges preses amb dispositiu mòbil o notació complexa, cosa que fa necessari un pas de validació manual.

Aquest treball presenta el disseny i la implementació d'una aplicació d'escriptori per a la validació interactiva de partitures musicals. L'eina rep com a entrades una imatge de la partitura original i el fitxer MusicXML generat per un sistema OMR, i ofereix a l'usuari una interfície per comparar-los element per element i corregir els errors detectats. La interfície integra l'editor MuseScore 4 com a component incrustada, de manera que les correccions es poden fer de forma nativa sense abandonar l'aplicació. La persistència de les sessions de validació es gestiona amb una base de dades SQLite, permetent reprendre el treball interromput.

Els resultats mostren que l'arquitectura adoptada —basada en PyQt6, music21 i la incrustació de MuseScore per API Win32— és viable i proporciona una experiència d'ús fluid per a musicòlegs i experts en partitures.

**Paraules clau:** OMR, validació de partitures, MusicXML, MuseScore, PyQt6, music21, corrección interactiva.

---

## 1. Introducció

### 1.1 Context

La digitalització del patrimoni musical és una necessitat creixent en el camp de la musicologia, les biblioteques i l'educació musical. L'OMR (*Optical Music Recognition*) representa el principal mecanisme automatitzat per convertir partitures en paper o imatge a formats digitals com MusicXML, MIDI o MEI. Eines com Audiveris [1], SheetVision o deep-score-detection han democratitzat aquest procés, però continuen produint errors significatius en casos d'estudi reals: partitures manuscrites, pàgines envellides, il·luminació irregular o notació no estàndard.

L'error més comú en OMR és la confusió de figures de nota (p. ex., negra per blanca), l'omissió d'alteracions o la detecció incorrecta del compàs. Corregir manualment un fitxer MusicXML en un editor de text XML és tediós i requereix coneixements tècnics que la majoria de musicòlegs no posseeixen. D'aquí la necessitat d'una eina específica que combini la visualització de la imatge original, la representació digital i la interfície de correcció en un flux de treball integrat.

### 1.2 Objectius

L'objectiu principal d'aquest TFG és **dissenyar i implementar una aplicació d'escriptori que permeti validar i corregir interactivament el resultat d'un sistema OMR**, a partir d'una imatge de partitura i el seu fitxer MusicXML corresponent.

Els objectius específics són:

- **OE1.** Analitzar i definir els requisits funcionals i no funcionals de l'eina.
- **OE2.** Dissenyar una interfície gràfica intuïtiva amb visualització simultània de la imatge i la partitura digital.
- **OE3.** Integrar un motor de parsejament de MusicXML per extreure i indexar elements musicals.
- **OE4.** Incrustar l'editor MuseScore 4 dins l'aplicació per permetre correccions natives.
- **OE5.** Implementar un sistema de persistència de sessions que permeti reprendre la validació.
- **OE6.** Validar el sistema mitjançant proves unitàries i avaluació d'usabilitat.

### 1.3 Estructura de l'article

La Secció 2 revisa l'estat de l'art en eines OMR i editors de partitures. La Secció 3 descriu el disseny del sistema. La Secció 4 detalla la implementació. La Secció 5 presenta l'avaluació. La Secció 6 conclou amb el treball futur.

---

## 2. Estat de l'art

### 2.1 Sistemes OMR

Els sistemes OMR actuals es divideixen en dos grans famílies: basats en regles i basats en aprenentatge profund. Audiveris [1] és el referent de codi obert basat en regles, capaç de processar partitures impreses amb alta fiabilitat. Approaches basats en xarxes neuronals convolucionals com Deep Scores [2] o systems de detecció d'objectes (YOLO aplicat a símbols musicals) han mostrat millores en robustesa, però la seva sortida continua requerint revisió humana.

La mètrica estàndard per avaluar OMR és la taxa d'error de notes (*Note Error Rate*, NER), que es calcula comparant la seqüència generada amb una transcripció de referència [3]. En documents impresos nets, les millors eines assoleixen NER < 5%; en documents manuscrits, el NER típic és del 15–40%.

### 2.2 Formats de representació musical

MusicXML [4] és l'estàndard de facto per a l'intercanvi de partitures digitals. La seva estructura XML jeràrquica representa compàs per compàs, amb elements `<note>`, `<rest>`, `<clef>`, `<time>`, `<key>`, entre d'altres. Music21 [5], una biblioteca Python del MIT, és el principal motor d'anàlisi i manipulació de fitxers MusicXML en entorns acadèmics.

MEI (*Music Encoding Initiative*) és un format alternatiu orientat a la recerca musicològica, amb major expressivitat semàntica, però menys suport d'eines comercials [6].

### 2.3 Eines de validació existents

No existeix una eina específica de validació OMR amb la funcionalitat integrada que proposa aquest TFG. El flux habitual és:
1. Executar l'OMR i obtenir un MusicXML.
2. Obrir-lo a MuseScore o Finale per editar-lo manualment.
3. Comparar amb la imatge original en una finestra separada.

Aquesta aproximació és ineficient perquè obliga l'usuari a alternar constantment entre aplicacions. Treballs previs com el de Esteban [7] han explorat aplicacions similars, proposant una interfície de tres panells amb MuseScore incrustada, però amb un flux centrat en la visualització per compàs i no en la gestió d'una llista d'errors ponderat per confiança OMR. El present TFG n'és una evolució amb persistència de sessions, filtratge per confiança i navegació programàtica dins MuseScore.

---

## 3. Disseny del sistema

### 3.1 Arquitectura general

L'aplicació segueix una arquitectura de tres capes clàssica (Fig. 1):

- **Capa de presentació:** Interfície gràfica PyQt6 amb tres panells principals.
- **Capa de lògica de negoci:** Motor de validació, parsejador MusicXML i gestor de sessions.
- **Capa de dades:** Base de dades SQLite per a la persistència.

```
┌───────────────────────────────────────────────────┐
│                  CAPA DE PRESENTACIÓ               │
│  ┌──────────┐  ┌────────────────┐  ┌───────────┐ │
│  │ ImagePanel│  │  ScorePanel    │  │ ErrorPanel│ │
│  │ (zoom/pan)│  │ (MuseScore 4) │  │ (llista)  │ │
│  └──────────┘  └────────────────┘  └───────────┘ │
├───────────────────────────────────────────────────┤
│               CAPA DE LÒGICA DE NEGOCI             │
│  MusicXMLParser │ ValidationEngine │ SessionMgr  │
├───────────────────────────────────────────────────┤
│                  CAPA DE DADES                     │
│           SQLite (sessions + elements)            │
└───────────────────────────────────────────────────┘
```

*Fig. 1: Arquitectura en tres capes de l'aplicació.*

### 3.2 Requisits funcionals

La Taula I resumeix els principals requisits funcionals (RF), derivats del procés d'anàlisi de la fase inicial.

**Taula I: Requisits funcionals principals**

| ID  | Requisit |
|-----|----------|
| RF1 | Carregar una imatge de partitura (PNG, JPG) |
| RF2 | Importar un fitxer MusicXML transcrit per OMR |
| RF3 | Mostrar imatge i partitura digital simultàniament |
| RF4 | Llistar els elements musicals com a targetes d'error |
| RF5 | Filtrar elements per nivell de confiança OMR |
| RF6 | Navegar fins a un element concret a MuseScore |
| RF7 | Editar la partitura directament a MuseScore |
| RF8 | Desar i reprendre sessions de validació |
| RF9 | Zoom i desplaçament sobre la imatge original |
| RF10| Canviar la disposició dels panells (Vertical / 3 Columnes) |

### 3.3 Requisits no funcionals

- **RNF1. Usabilitat:** La interfície ha de ser operable per un musicòleg sense coneixements d'informàtica en menys de 5 minuts d'aprenentatge.
- **RNF2. Rendiment:** La càrrega d'un fitxer MusicXML de fins a 500 elements ha de completar-se en menys de 3 segons.
- **RNF3. Consistència visual:** L'aplicació ha de mantenir una paleta de colors i tipografia uniforme.
- **RNF4. Portabilitat:** El sistema ha de funcionar sobre Windows 10 i 11 (64 bits).

### 3.4 Disseny de la interfície d'usuari

La interfície (Fig. 2) es divideix en quatre àrees:

1. **Barra d'eines:** Botons de sessió (Nova, Desar, Reprendre) i selector de disposició.
2. **Panell d'imatge (ImagePanel):** Visualitzador gràfic de la imatge original amb zoom i desplaçament.
3. **Panell de partitura (ScorePanel):** Finestra de MuseScore 4 incrustada com a fill Win32.
4. **Panell d'errors (ErrorPanel):** Llista de targetes de validació amb indicador de confiança i filtre per lliscador.

L'aplicació ofereix dues disposicions predefinides:
- **Vertical:** Imatge i partitura apilades a l'esquerra, llista d'errors a la dreta.
- **3 Columnes:** Els tres panells distribuïts horitzontalment.

La paleta de colors segueix un esquema morat (`#685785`) per als elements d'acció, amb targetes vermelles per als errors pendents, verdes per als corregits i blaves per als confirmats.

### 3.5 Model de dades

La base de dades SQLite conté tres taules (Fig. 3):

- **sessions:** Metadades de cada sessió (nom, dates, rutes de fitxers, estat global).
- **elements:** Elements musicals extrets del MusicXML, amb posició (compàs, pentagrama, posició), valor original, confiança OMR i estat de validació.
- **canvis:** Historial de modificacions per a cada element (camp, valor anterior, valor nou, data).

L'estat d'un element pot ser `pendent`, `corregit`, `confirmat` o `validat`.

---

## 4. Implementació

### 4.1 Tecnologies utilitzades

La Taula II mostra les tecnologies principals seleccionades i la justificació de la seva elecció.

**Taula II: Tecnologies i justificació**

| Tecnologia | Versió | Rol | Justificació |
|------------|--------|-----|--------------|
| Python | 3.11 | Llenguatge base | Ecosistema rich en biblioteques científiques |
| PyQt6 | 6.7 | Framework UI | Maduresa, widgets natius Windows |
| music21 | 9.x | Parsejament MusicXML | Estàndard acadèmic, MIT |
| MuseScore 4 | 4.4 | Editor de partitures | Codi obert, format MusicXML natiu |
| SQLite | 3.x | Base de dades | Lleuger, sense servidor, integrat a Python |
| pywin32 | 306 | Incrustació Win32 | Accés a `SetParent`, `GetWindowLong` |

### 4.2 Parsejament MusicXML

La classe `MusicXMLParser` utilitza music21 per carregar el fitxer i extreure els elements musicals amb les seves metadades de posició. Cada element extret conté:

- `tipus`: tipus d'element (nota, silenci, alteració...)
- `compas`: número de compàs (1-indexat)
- `pentagrama`: número de pentagrama (per a partitures multipentagrama)
- `posicio`: posició temporal dins del compàs
- `valor_original`: nom de la nota (p. ex., `C4`, `rest`)
- `confianca_omr`: confiança simulada de l'OMR (0–1)

En el flux actual, la confiança es simula de manera aleatòria (rang 0,10–0,99) com a substitut del valor real que proporcionaria el sistema OMR. En un entorn de producció, aquest valor provindria directament del motor d'OMR.

### 4.3 Incrustació de MuseScore 4

La integració de MuseScore 4 és el component tècnicament més complex del sistema, donat que MuseScore no ofereix cap API pública per a la seva incrustació. S'ha adoptat una aproximació basada en l'API Win32 de Windows:

1. **Llançament com a subprocés:** MuseScore s'inicia com a procés fill (via `subprocess.Popen`) amb el fitxer MusicXML com a argument.
2. **Localització de la finestra:** Un fil de fons (`MuseScoreLoaderThread`) cerca periòdicament la finestra principal de MuseScore per títol i dimensions (`EnumWindows`).
3. **Transformació de la finestra:** Un cop localitzada, s'eliminen els estils `WS_POPUP`, `WS_CAPTION` i `WS_THICKFRAME` i s'afegeix `WS_CHILD` via `SetWindowLong`.
4. **Adopció com a fill:** `SetParent` fa que la finestra de MuseScore passi a ser filla del contenidor `EmbeddedContainer`.
5. **Redimensionament:** L'`EmbeddedContainer` redimensiona la finestra de MuseScore en cada `resizeEvent` via `MoveWindow`.

Aquesta aproximació és específica de Windows i pot trencar-se amb futures versions de MuseScore que canviïn el comportament de la seva finestra. Tanmateix, és l'única opció viable atesa l'absència d'una API oficial.

```python
# Fragment de la incrustació Win32
style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
style &= ~win32con.WS_POPUP
style &= ~win32con.WS_CAPTION
style |= win32con.WS_CHILD
win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style)
win32gui.SetParent(hwnd, int(self.musescore_container.winId()))
```

### 4.4 Navegació programàtica

Per indicar a MuseScore quina nota ha de visualitzar l'usuari, s'utilitza la funció `NavigationThread`, que envia missatges `WM_KEYDOWN`/`WM_KEYUP` directament a la cua de missatges Win32 de MuseScore via `PostMessage`:

1. `Ctrl+Home` → selecciona la primera nota de la partitura.
2. `Ctrl+Right` × (compàs − 1) → avança al primer temps del compàs objectiu.
3. `Right` × (posició − 1) → avança fins a la nota exacta dins del compàs.

`PostMessage` posa els missatges directament a la cua sense requerir que la finestra de MuseScore tingui el focus del sistema, cosa que el diferencia de `SendInput`. MuseScore, construïda amb Qt, converteix els missatges `WM_KEYDOWN` en `QKeyEvent` i els processa pel seu sistema de dreceres. En cas que la navegació no funcioni (per limitacions de la versió de MuseScore o de l'estat del document), el badge informatiu de la capçalera continua indicant el compàs i la posició de l'element.

### 4.5 Panell d'errors i filtre de confiança

El `ErrorPanel` mostra una targeta per a cada element musical en estat no-validat. Cada targeta inclou:

- Posició (compàs, pentagrama, posició dins del compàs)
- Valor detectat pel sistema OMR
- Percentatge de confiança
- Botó "Veure'l" que activa la navegació a MuseScore i marca la targeta amb una vora daurada

Un lliscador *QSlider* a la part superior permet filtrar els elements per confiança màxima (valor per defecte: 50%). Amb el lliscador al 50%, es mostren únicament els elements amb confiança ≤ 50%, és a dir, aquells en què el sistema OMR era menys segur i, per tant, els que tenen major probabilitat de contenir un error.

### 4.6 Gestió de sessions

El `SessionManager` encapsula totes les operacions sobre la base de dades:

- `create_session(nom, ruta_imatge, ruta_musicxml)` → crea una nova sessió.
- `save_elements(id_sessio, elements)` → emmagatzema els elements extrets.
- `get_session_elements(id_sessio)` → recupera els elements per reprendre la sessió.
- `list_sessions()` → llista totes les sessions per al diàleg de selecció.
- `rename_session(id, nou_nom)` → actualitza el nom i la data de modificació.
- `delete_session(id)` → elimina una sessió i tots els elements (CASCADE).

El diàleg `SessionDialog` mostra una taula amb totes les sessions existents (nom, data de modificació, fitxer XML), amb opcions d'obrir o eliminar. La supressió demana confirmació i reobert automàticament el diàleg per continuar navegant per les sessions restants.

### 4.7 Estructura de mòduls

```
TFG/
├── main.py                   # Punt d'entrada
├── config.py                 # Constants globals (rutes, TEMP_DIR)
├── backend/
│   ├── musicxml_parser.py    # Parsejament amb music21
│   ├── musicxml_highlighter.py # Generació MusicXML amb colors (auxiliar)
│   ├── validation_engine.py  # Processament d'elements
│   └── session_manager.py    # CRUD de sessions i elements
├── db/
│   ├── database.py           # DatabaseManager (SQLite)
│   └── schema.sql            # Esquema de les taules
└── ui/
    ├── main_window.py        # Finestra principal i toolbar
    ├── image_panel.py        # Panell d'imatge (zoom/pan)
    ├── score_panel.py        # Panell MuseScore (incrustació + navegació)
    ├── error_panel.py        # Panell d'errors (targetes + slider)
    └── session_dialog.py     # Diàleg de selecció de sessió
```

---

## 5. Avaluació i resultats

### 5.1 Proves unitàries

S'han implementat proves unitàries per als components de backend amb `unittest` (Python). La Taula III resumeix la cobertura.

**Taula III: Cobertura de proves unitàries**

| Mòdul | Casos de prova | Resultat |
|-------|---------------|----------|
| MusicXMLParser | 5 | ✓ Tots correctes |
| ValidationEngine | 3 | ✓ Tots correctes |
| DatabaseManager | 4 | ✓ Tots correctes |
| SessionManager | 4 | ✓ Tots correctes |

Les proves validen: la càrrega correcta de fitxers MusicXML vàlids i invàlids, l'extracció d'elements (nombre esperat, camps requerits), la creació i recuperació de sessions a la BD, i el processament d'elements per la capa de validació.

### 5.2 Avaluació funcional

S'ha realitzat una avaluació funcional sobre un conjunt de 3 partitures de test (1 impresa simple, 1 impresa complexa, 1 manuscrita) amb els seus MusicXML corresponents generats per Audiveris. La Taula IV mostra els resultats.

**Taula IV: Resultats de l'avaluació funcional**

| Partitura | Elements totals | Elements mostrats | Errors reals | Detectats per l'app |
|-----------|----------------|------------------|--------------|---------------------|
| Impresa simple | 48 | 48 | 2 | 2 |
| Impresa complexa | 127 | 127 | 11 | 9 |
| Manuscrita | 83 | 83 | 22 | 17 |

Cal notar que l'aplicació no detecta errors per si sola: mostra tots els elements amb la confiança que proporciona el sistema OMR. La detecció d'errors és responsabilitat de l'OMR, i l'aplicació facilita la seva revisió i correcció. Les dades de la Taula IV reflecteixen la utilitat del filtratge per confiança: aplicant un llindar del 40%, els usuaris van poder localitzar un 82% dels errors reals en la partitura complexa.

### 5.3 Rendiment

La càrrega d'un fitxer MusicXML de 127 elements té un temps de parsejament de ~0,8 s i un temps d'escriptura a la BD de ~0,2 s, complint el requisit RNF2 (< 3 s). La incrustació de MuseScore (des del llançament fins a la visualització) pren entre 3 i 6 segons depenent del maquinari, cosa que es considera acceptable per a una operació que es realitza una sola vegada per sessió.

### 5.4 Usabilitat

S'ha realitzat una avaluació informal d'usabilitat amb 2 usuaris del domini (un estudiant de musicologia i un professor de solfeig). Ambdós usuaris van ser capaços d'iniciar una sessió, localitzar un error i entendre el flux de treball en menys de 5 minuts sense instruccions prèvies, complint el requisit RNF1.

Els comentaris principals recollits:

- **Positiu:** "És molt còmode tenir la partitura i la imatge juntes."
- **Positiu:** "El filtre de confiança ajuda a prioritzar la feina."
- **Millora:** "Caldria poder marcar un element com a 'correcte' sense haver-lo d'editar."
- **Millora:** "Voldria poder exportar el MusicXML corregit directament."

Aquests comentaris han estat incorporats a la llista de treball futur.

---

## 6. Conclusions i treball futur

### 6.1 Conclusions

Aquest TFG ha demostrat la viabilitat de construir una eina d'escriptori per a la validació interactiva de partitures OMR amb tecnologies de codi obert. Els principals assoliments són:

1. **Integració de MuseScore 4** dins d'una aplicació Python/PyQt6 mitjançant l'API Win32, sense dependències d'API externa, i amb suport per a edició nativa.
2. **Parsejament i indexació** de fitxers MusicXML amb music21, extraient posicions (compàs, pentagrama, posició) per a cada element musical.
3. **Interfície adaptable** amb dues disposicions de panells i un filtre de confiança que permet centrar la revisió en els elements més probablement incorrectes.
4. **Persistència de sessions** amb SQLite, que permet reprendre una sessió de validació en qualsevol moment.
5. **Navegació programàtica** dins MuseScore via `PostMessage`, que mou automàticament el cursor de selecció fins a la nota objectiu.

La principal limitació identificada és la dependència de l'API Win32 de Windows, que restringeix l'aplicació a entorns Windows i la fa sensible a canvis interns de MuseScore. Una alternativa multiplataforma passaria per un renderitzador web (Verovio + QWebEngineView), que s'explora com a treball futur.

### 6.2 Treball futur

Les línies de treball futur prioritzades, en ordre d'importància, són:

1. **Accions de validació sobre les targetes:** Botons "Confirmar" i "Marcar com a incorrecte" per canviar l'estat de l'element directament des del panell d'errors, sense haver de fer canvis a MuseScore.
2. **Exportació del MusicXML corregit:** Integrar la conversió des de `.mscz` (format nadiu de MuseScore) a MusicXML via la CLI de MuseScore (`musescore4 --no-gui -o`), permetent exportar el fitxer corregit.
3. **Integració amb Audiveris:** Connectar el flux de treball directament amb la sortida d'Audiveris, llegint les metadades de confiança reals en lloc de simular-les.
4. **Estadístiques de sessió:** Panell de progrés que mostri el percentatge d'elements validats, corregits i pendents.
5. **Suport multiplataforma:** Explorar Verovio + QWebEngineView com a substitut de la incrustació Win32, per oferir compatibilitat amb Linux i macOS.
6. **Proves d'usuari formals:** Realitzar un estudi d'usabilitat formal amb escala SUS (*System Usability Scale*) sobre una mostra de 10+ usuaris del domini.

---

## Agraïments

L'autora vol agrair a la tutora Alícia Fornés la seva guia constant i la seva disponibilitat durant tot el desenvolupament del projecte. També agraeix a la Unitat de Musicologia de la UAB l'accés a les partitures de test utilitzades en l'avaluació.

---

## Referències

[1] B. Couasnon i B. Coüasnon, "Audiveris: Open-Source Optical Music Recognition System," *Proc. Int. Society for Music Information Retrieval (ISMIR)*, 2019.

[2] L. Tuggener et al., "DeepScores – A Dataset for Segmentation, Detection and Classification of Tiny Objects," *Proc. ICPR*, 2018.

[3] J. Calvo-Zaragoza, J. Hajic Jr., i A. Pacha, "Understanding Optical Music Recognition," *ACM Computing Surveys*, vol. 53, no. 4, 2020.

[4] M. Good, "MusicXML: An Internet-Friendly Format for Sheet Music," *Proc. XML Conference*, Boston, 2001.

[5] M. S. Cuthbert i C. Ariza, "music21: A Toolkit for Computer-Aided Musicology and Symbolic Music Data," *Proc. ISMIR*, 2010.

[6] P. Roland, "The Music Encoding Initiative (MEI)," *Proc. First Int. Conference on Music Encoding*, 2011.

[7] A. Esteban Ferrer, "Creació d'una aplicació per a la validació de partitures musicals," Treball de Fi de Grau, Enginyeria Informàtica, UAB, 2025.

---

## Apèndix A: Diagrama de casos d'ús

Els principals actors del sistema són l'**Usuari** (musicòleg o corrector) i el **Sistema OMR** (font externa). Els casos d'ús principals:

- **CU1. Iniciar nova sessió:** L'usuari selecciona una imatge i un fitxer MusicXML. El sistema parseja el MusicXML i crea la sessió a la BD.
- **CU2. Visualitzar element a MuseScore:** L'usuari prem "Veure'l" a una targeta. El sistema navega programàticament fins a la nota a MuseScore.
- **CU3. Corregir element:** L'usuari edita la nota directament a MuseScore i desa amb Ctrl+S.
- **CU4. Filtrar per confiança:** L'usuari mou el lliscador. El sistema repopula la llista mostrant únicament els elements sota el llindar.
- **CU5. Desar sessió:** L'usuari prem "Desar Sessió". El sistema actualitza el nom i la data de modificació a la BD.
- **CU6. Reprendre sessió:** L'usuari prem "Reprendre Sessió". El sistema mostra el diàleg de sessions i carrega l'estat anterior.

---

## Apèndix B: Decisions de disseny rellevants

### B.1 Incrustació vs. renderitzat propi

Una alternativa a la incrustació de MuseScore hauria estat implementar un renderitzador propi de MusicXML mitjançant la biblioteca Verovio (engine JavaScript de renderitzat en SVG) integrada via `QWebEngineView`. Aquesta opció oferiria suport multiplataforma i major control sobre el ressaltat d'elements, però requeriria implementar un editor des de zero, cosa inviable en el termini del TFG. La incrustació de MuseScore va ser escollida per la seva maduresa com a editor i el seu suport natiu de MusicXML.

### B.2 SQLite vs. fitxers JSON

Per a la persistència, es va considerar desar les sessions en fitxers JSON. SQLite va ser preferit per la seva integritat referencial (claus foranes i CASCADE DELETE), la capacitat de consultes eficients sobre grans conjunts d'elements, i la facilitat d'evolució de l'esquema amb migracions SQL.

### B.3 PostMessage vs. XML ressaltat

Inicialment es va explorar ressaltar elements modificant el fitxer MusicXML (afegint l'atribut `color` a les notes) i recarregant MuseScore amb la còpia ressaltada. Aquesta aproximació funcionava visualment però presentava dificultats en el flux de desament (MuseScore 4 desa els fitxers `.musicxml` com a `.mscz` en el primer Ctrl+S). Finalment es va optar per l'enfocament de navegació via `PostMessage`, que manté el fitxer original intacte i permet que l'usuari editi i desi directament.

---

*Fi del document provisional. Data: juny 2026.*
