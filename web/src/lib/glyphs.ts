/**
 * A picture for a word, where a picture is honest.
 *
 * Most B1 vocabulary is abstract. A glyph for concrete words; for everything
 * else the gender colour and the sentence it was met in.
 */

const GLYPHS: Record<string, string> = {
  mann: "👨", frau: "👩", kind: "🧒", junge: "👦", mädchen: "👧", baby: "👶",
  familie: "👨‍👩‍👧", mutter: "👩", vater: "👨", eltern: "👫", freund: "🧑‍🤝‍🧑",
  freundin: "👭", bruder: "👦", schwester: "👧", oma: "👵", opa: "👴",
  arzt: "👨‍⚕️", ärztin: "👩‍⚕️", lehrer: "👨‍🏫", polizist: "👮", koch: "👨‍🍳",
  haus: "🏠", wohnung: "🏢", zimmer: "🛏️", küche: "🍳", bad: "🛁", tür: "🚪",
  fenster: "🪟", bett: "🛏️", stuhl: "🪑", tisch: "🪑", lampe: "💡", schlüssel: "🔑",
  garten: "🌳", treppe: "🪜", miete: "💶", heizung: "🔥",
  brot: "🍞", brötchen: "🥐", käse: "🧀", fleisch: "🥩", fisch: "🐟", ei: "🥚",
  apfel: "🍎", banane: "🍌", obst: "🍇", gemüse: "🥕", kartoffel: "🥔", salat: "🥗",
  suppe: "🍲", kuchen: "🍰", schokolade: "🍫", zucker: "🧂", salz: "🧂",
  wasser: "💧", kaffee: "☕", tee: "🍵", milch: "🥛", bier: "🍺", wein: "🍷",
  essen: "🍽️", trinken: "🥤", restaurant: "🍽️", lokal: "🍻", frühstück: "🥐",
  auto: "🚗", zug: "🚆", bus: "🚌", fahrrad: "🚲", flugzeug: "✈️", flughafen: "🛫",
  bahnhof: "🚉", straße: "🛣️", weg: "🛤️", reise: "🧳", koffer: "🧳", ticket: "🎫",
  hotel: "🏨", stadt: "🏙️", dorf: "🏘️", land: "🗺️", karte: "🗺️", lkw: "🚚",
  arbeit: "💼", büro: "🏢", job: "💼", beruf: "🧑‍💼", chef: "🧑‍💼", firma: "🏢",
  schule: "🏫", uni: "🎓", buch: "📕", heft: "📓", stift: "✏️", bleistift: "✏️",
  computer: "💻", handy: "📱", telefon: "📞", brief: "✉️", praktikum: "🧑‍🎓",
  prüfung: "📝", zeugnis: "📜", geld: "💶", bank: "🏦", preis: "🏷️",
  kopf: "🧠", hand: "✋", auge: "👁️", ohr: "👂", mund: "👄", herz: "❤️",
  bein: "🦵", zahn: "🦷", krank: "🤒", gesund: "💪", apotheke: "💊", medikament: "💊",
  tag: "☀️", nacht: "🌙", morgen: "🌅", abend: "🌆", woche: "📅", monat: "🗓️",
  jahr: "📆", uhr: "🕐", zeit: "⏳", wetter: "🌤️", sonne: "☀️", regen: "🌧️",
  schnee: "❄️", wind: "💨", sommer: "🏖️", winter: "⛄", herbst: "🍂",
  musik: "🎵", film: "🎬", sport: "⚽", fußball: "⚽", spiel: "🎲", party: "🎉",
  urlaub: "🏖️", hund: "🐕", katze: "🐈", blume: "🌸", baum: "🌳",
};

const STRIP = ["die ", "der ", "das "];

export function glyphFor(lemma = ""): string | null {
  let key = lemma.toLowerCase().trim();
  for (const article of STRIP) if (key.startsWith(article)) key = key.slice(4);
  if (GLYPHS[key]) return GLYPHS[key] ?? null;
  for (const [word, glyph] of Object.entries(GLYPHS)) {
    if (word.length >= 4 && key.endsWith(word)) return glyph;
  }
  return null;
}

/** der = blue, die = red, das = green. Used everywhere gender is shown. */
export const genderClass = (gender: string | null | undefined): string =>
  gender ? `g-${gender}` : "g-none";
