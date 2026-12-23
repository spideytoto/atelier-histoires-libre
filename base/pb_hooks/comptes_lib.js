// Fonctions communes aux routes de atelier.pb.js (chaque route PocketBase est isolée : d'où ce fichier).
const FORMAT = /^[A-Z]{2}[0-9]{4}$/
const ESSAIS = 10 // codes faux de suite avant une pause
const PAUSE = 5 * 60 * 1000

function empreinte(app, pin) {
  return $security.hs256(pin, app.findCollectionByNameOrId("users").authToken.secret)
}

function lirePin(brut) {
  const pin = String(brut || "").trim().toUpperCase()
  if (!FORMAT.test(pin)) throw new BadRequestError("Le code PIN a 2 lettres puis 4 chiffres (exemple : AB1234).")
  return pin
}

function verifierPause(app) {
  const etat = app.store().get("pin_essais")
  if (etat && etat.n >= ESSAIS && Date.now() - etat.t < PAUSE) {
    throw new TooManyRequestsError("Trop de codes faux. Réessaie dans 5 minutes.")
  }
}

function noterEchec(app) {
  const etat = app.store().get("pin_essais")
  const recent = etat && Date.now() - etat.t < PAUSE
  app.store().set("pin_essais", { n: recent ? etat.n + 1 : 1, t: Date.now() })
}

module.exports = { empreinte, lirePin, verifierPause, noterEchec }
