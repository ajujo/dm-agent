# SOURCE-MAP — W2 (R3): trazabilidad del catálogo SRD 5.2.1

- **Wave:** W2 del plan R3. **Ticket:** R3-01.
- **Fuente normativa:** *System Reference Document* **v5.2.1** (SRD 5.2.1), CC-BY-4.0,
  idioma oficial preferido: **español** (H2-FROZEN).
- **Artefactos fuente usados (descargados fuera del repo, no versionados):**

| Artefacto | URL oficial | sha256 |
|---|---|---|
| SRD 5.2.1 ES (PDF) | `https://media.dndbeyond.com/compendium-images/srd/5.2/SP_SRD_CC_v5.2.1.pdf` | `9ecc1b980016b104004424a4323a65cdd6b396fce4f12b49bc524ebbab8088b5` |
| SRD 5.2.1 ES (texto `pdftotext -layout`) | derivado del anterior | `00d80289404a3f2cb8d8116bd393c82fd9a252abcbe2dfd276c5435b780fe256` |
| SRD 5.2.1 EN (PDF, cross-check) | `https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf` | `8974902d109d6e63672d7c490bde9ccf052410503d9cfa768237154fbc5e3d87` |
| SRD 5.2.1 EN (texto `pdftotext`) | derivado del anterior | `3e80f81af24e7de1973df3bf274b12c1b139e98d019ad3c1e450f1835b94183d` |

El PDF **no** se versiona (W0 estableció evidencia de fuente sin volcar el SRD completo).
El `fuente.atribucion` del catálogo reproduce la declaración de atribución que pide el
propio SRD 5.2.1 (página legal de la edición ES).

## 1. Clases

| id | campo | valor | localizador fuente (SRD 5.2.1 ES) | transformación |
|---|---|---|---|---|
| `fighter` | `nombre` | Guerrero | sección «Guerrero» | traducción/display oficial ES |
| `fighter` | `dado_golpe` | 10 | «Atributos básicos de guerrero» → «Dado de puntos de golpe: 1d10 por nivel» | `1d10` → entero `10` |
| `fighter` | `es_lanzador` | false | tabla de rasgos de guerrero nivel 1 (sin «Lanzamiento de conjuros») | presencia/ausencia del rasgo |
| `fighter` | `equipo_inicial` | cota de malla, espadón, mangual, 8 jabalinas, paquete de explorador de mazmorras | «Equipo inicial» → opción **A** | opción A; se omite la moneda (R4-05) |
| `fighter` | `ca_base_equipo`/`tope_destreza`/`escudo` | 16 / 0 / 0 | tabla «Armaduras»: cota de malla CA 16 (pesada, sin Des) | derivación de la armadura equipada (ver §4) |
| `fighter` | `sugerencia_atributos` | (15,14,13,8,10,12) | tabla «Conjunto estándar por clase» → Guerrero | copia directa |
| `rogue` | `nombre` | Pícaro | sección «Pícaro» | display oficial ES |
| `rogue` | `dado_golpe` | 8 | «Atributos básicos de pícaro» → `1d8` | `1d8` → `8` |
| `rogue` | `es_lanzador` | false | rasgos de pícaro nivel 1 | ausencia |
| `rogue` | `equipo_inicial` | armadura de cuero, 2 dagas, espada corta, arco corto, 20 flechas, aljaba, herramientas de ladrón, paquete de ladrón | «Equipo inicial» → opción **A** | opción A; sin moneda |
| `rogue` | CA | 11 / 10 / 0 | tabla «Armaduras»: armadura de cuero CA 11 + Des (sin tope) | `tope=10` = sin tope (ver §4) |
| `rogue` | `sugerencia_atributos` | (12,15,13,14,10,8) | «Conjunto estándar por clase» → Pícaro | copia |
| `cleric` | `nombre` | Clérigo | sección «Clérigo» | display oficial ES |
| `cleric` | `dado_golpe` | 8 | «Atributos básicos de clérigo» → `1d8` | `1d8` → `8` |
| `cleric` | `es_lanzador` | true | rasgos de clérigo nivel 1: «Lanzamiento de conjuros» | presencia (identidad, sin hechizos) |
| `cleric` | `equipo_inicial` | camisa de malla, escudo, maza, paquete de sacerdote, símbolo sagrado | «Equipo inicial» → opción **A** | opción A; sin moneda |
| `cleric` | CA | 13 / 2 / 2 | tabla «Armaduras»: camisa de malla CA 13 + Des (máx. 2); escudo +2 | derivación |
| `cleric` | `sugerencia_atributos` | (14,8,13,10,15,12) | «Conjunto estándar por clase» → Clérigo | copia |
| `wizard` | `nombre` | Mago | sección «Mago» | display oficial ES |
| `wizard` | `dado_golpe` | 6 | «Atributos básicos de mago» → `1d6` | `1d6` → `6` |
| `wizard` | `es_lanzador` | true | rasgos de mago nivel 1: «Lanzamiento de conjuros» | presencia (identidad, sin hechizos) |
| `wizard` | `equipo_inicial` | 2 dagas, canalizador arcano (bastón), libro de conjuros, paquete de erudito, túnica | «Equipo inicial» → opción **A** | opción A; sin moneda |
| `wizard` | CA | 10 / 10 / 0 | sin armadura: «CA base = 10 + mod. por Destreza» | unarmored |
| `wizard` | `sugerencia_atributos` | (8,12,13,15,14,10) | «Conjunto estándar por clase» → Mago | copia |

## 2. Especies

| id | `nombre` | `descripcion` | localizador |
|---|---|---|---|
| `human` | Humano | Pueblo versátil y ambicioso, conocido por su capacidad de adaptación y su afán de superación. | «Descripciones de las especies» → Humano (rasgos Diestro/Ingenioso/Versátil) |
| `dwarf` | Enano | Pueblo recio y tenaz de las montañas, célebre por su resistencia y su afinidad con la piedra y el metal. | → Enano (Aguante/Resistencia/Afinidad con la piedra) |
| `elf` | Elfo | Pueblo longevo y de gracia sobrenatural, ligado a la magia feérica y a antiguos linajes. | → Elfo (Linaje élfico/feérico, Trance, Sentidos agudos) |
| `halfling` | Mediano | Pueblo menudo y afortunado, valorado por su agilidad, su sigilo natural y su buen ánimo. | → Mediano (Agilidad/Fortuna/Sigiloso/Valiente) |

`descripcion`: **texto de presentación del proyecto**, conciso y no reglamentario (H2:
«descripción breve no reglamentaria»). No copia prosa extensa del SRD ni añade mecánica;
solo caracteriza cada especie a partir de sus rasgos fuente.

## 3. Trasfondos

| id | `nombre` | `descripcion` | localizador |
|---|---|---|---|
| `acolyte` | Acólito | Servidor de un templo o culto, formado en los ritos y las enseñanzas de su fe. | «Descripciones de trasfondos» → Acólito |
| `criminal` | Criminal | Personaje con contactos en el hampa y experiencia en los bajos fondos. | → Criminal |
| `sage` | **Erudito** | Estudioso dedicado a los secretos del multiverso, los libros y las tradiciones antiguas. | → Erudito (el SRD ES no usa «Sabio») |
| `soldier` | Soldado | Veterano de la guerra, disciplinado y curtido en la vida militar. | → Soldado |

`sage` conserva el **ID** congelado `sage`; el **display** sigue la edición oficial ES
(`Erudito`). `descripcion` = texto de presentación del proyecto, conciso.

## 4. Paquete de creación: elección y codificación

- **Opción elegida: A para las cuatro clases.** La opción B es solo moneda (110/55/155/100
  po), y R3 **no modela economía** (R4-05): el esquema W1 no tiene campo de oro. Por tanto
  A es la única opción representable; no hay adjudicación de diseño pendiente.
- **Moneda omitida** del `equipo_inicial` (R3 no modela oro).
- **`equipado`**: armadura y escudo del paquete = `true` (se llevan puestos); resto `false`.
- **`ca_base_equipo` / `tope_destreza` / `escudo`** = datos de creación derivados de la
  armadura del paquete y de la tabla «Armaduras» del SRD 5.2.1:
  - cota de malla → CA 16, sin Destreza (tope 0);
  - armadura de cuero → CA 11 + Des (sin tope);
  - camisa de malla → CA 13 + Des (máx. 2); escudo → +2;
  - sin armadura → 10 + Des.
- **Codificación de «sin tope»**: el esquema W1 exige `tope_destreza: int`. En el dominio
  R3, `Atributos` limita Des a 30 ⇒ modificador máximo +10. Se codifica «sin tope» como
  `10`, que nunca recorta un valor legal. Es una **codificación de representación**, no un
  hecho SRD adicional; el hecho fuente es «sin tope».
- W2 **no calcula** CA; solo materializa los datos de creación. El cálculo es W4 (R3-A6);
  R4-04 generaliza el equipo.

## 5. Fuente / licencia

- `fuente.sistema = "srd_5.2.1"`, `fuente.version = "5.2.1"`, `fuente.licencia =
  "CC-BY-4.0"`, `fuente.idioma = "es"`, `fuente.atribucion` = declaración CC-BY-4.0 del SRD.
- **Sin fuente por entrada** (F-6). Los ficheros `especies.json`/`trasfondos.json` no
  duplican la metadata de fuente.
- Sin material no-SRD: 0 entradas fuera del conjunto H2.
