/// <reference path="../pb_data/types.d.ts" />
// Comptes de l'Atelier : le premier compte créé devient administrateur, il crée ensuite les autres.

routerAdd("GET", "/api/atelier/etat", (e) => {
  return e.json(200, { premier: e.app.countRecords("users") === 0 })
})

routerAdd("POST", "/api/atelier/compte", (e) => {
  const lib = require(`${__hooks}/comptes_lib.js`)
  const corps = new DynamicModel({ nom: "", pin: "", admin: false })
  e.bindBody(corps)
  const nom = String(corps.nom || "").trim().slice(0, 60)
  if (!nom) throw new BadRequestError("Il manque le nom.")
  const pin = lib.lirePin(corps.pin)

  let compte
  let premier = false
  // Transaction : deux demandes en même temps ne peuvent pas créer deux « premiers » comptes
  e.app.runInTransaction((tx) => {
    premier = tx.countRecords("users") === 0
    if (!premier && !(e.auth && e.auth.getBool("admin"))) {
      throw new ForbiddenError("Seul un compte administrateur peut créer un compte.")
    }
    const empreinte = lib.empreinte(tx, pin)
    if (tx.countRecords("users", $dbx.hashExp({ pin_hash: empreinte })) > 0) {
      throw new BadRequestError("Ce code PIN est déjà pris, choisis-en un autre.")
    }
    compte = new Record(tx.findCollectionByNameOrId("users"))
    compte.set("name", nom)
    compte.set("email", `${$security.randomStringWithAlphabet(15, "abcdefghijklmnopqrstuvwxyz0123456789")}@atelier.invalid`)
    compte.set("password", $security.randomString(40))
    compte.set("verified", true)
    compte.set("admin", premier || corps.admin)
    compte.set("pin_hash", empreinte)
    tx.save(compte)
  })
  return premier ? $apis.recordAuthResponse(e, compte, "pin") : e.json(200, { id: compte.id })
})

routerAdd("DELETE", "/api/atelier/compte/{id}", (e) => {
  if (!e.auth || !e.auth.getBool("admin")) throw new ForbiddenError("Seul un compte administrateur peut supprimer un compte.")
  const id = e.request.pathValue("id")
  if (id === e.auth.id) throw new BadRequestError("Tu ne peux pas supprimer ton propre compte.")
  e.app.delete(e.app.findRecordById("users", id))
  return e.noContent(204)
}, $apis.requireAuth("users"))

routerAdd("POST", "/api/pin-login", (e) => {
  const lib = require(`${__hooks}/comptes_lib.js`)
  const corps = new DynamicModel({ pin: "" })
  e.bindBody(corps)
  lib.verifierPause(e.app)
  const pin = lib.lirePin(corps.pin)
  let compte
  try {
    compte = e.app.findFirstRecordByData("users", "pin_hash", lib.empreinte(e.app, pin))
  } catch (_) {
    lib.noterEchec(e.app)
    throw new BadRequestError("Code PIN incorrect.")
  }
  e.app.store().remove("pin_essais")
  return $apis.recordAuthResponse(e, compte, "pin")
})

// Utilisée par atelier.py avant de relayer une demande vers le modèle de texte ou le conteur
routerAdd("GET", "/api/atelier/acces", (e) => e.noContent(204), $apis.requireAuth("users"))
routerAdd("GET", "/api/atelier/acces-admin", (e) => {
  if (!e.auth.getBool("admin")) throw new ForbiddenError("Réservé à un administrateur.")
  return e.noContent(204)
}, $apis.requireAuth("users"))
