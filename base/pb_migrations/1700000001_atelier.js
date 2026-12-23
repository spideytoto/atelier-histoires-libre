/// <reference path="../pb_data/types.d.ts" />
// Crée toutes les collections de l'Atelier au premier démarrage. Rien à faire à la main.
migrate((app) => {
  const CONNECTE = '@request.auth.id != ""'
  const texte = (name, max = 5000, extra = {}) => ({ name, type: "text", max, ...extra })
  const nombre = (name) => ({ name, type: "number" })
  const image = (name, thumbs = []) => ({
    name, type: "file", maxSelect: 1, maxSize: 10485760, thumbs,
    mimeTypes: ["image/png", "image/jpeg", "image/webp", "image/gif"],
  })
  const lien = (name, collectionId, extra = {}) => ({ name, type: "relation", collectionId, maxSelect: 1, ...extra })
  const dates = () => [
    { name: "created", type: "autodate", onCreate: true, onUpdate: false },
    { name: "updated", type: "autodate", onCreate: true, onUpdate: true },
  ]
  const collection = (name, fields, regles, indexes = []) => {
    const c = new Collection({
      type: "base", name, fields: fields.concat(dates()), indexes,
      listRule: regles.lire, viewRule: regles.lire, createRule: regles.creer, updateRule: regles.modifier, deleteRule: regles.supprimer,
    })
    app.save(c)
    return app.findCollectionByNameOrId(name)
  }

  // Comptes : créés seulement par les routes de pb_hooks/atelier.pb.js, connexion par PIN uniquement
  const users = app.findCollectionByNameOrId("users")
  users.fields.add(new BoolField({ name: "admin" }))
  users.fields.add(new TextField({ name: "pin_hash", hidden: true, max: 100 }))
  users.indexes = users.indexes.concat(["CREATE UNIQUE INDEX idx_users_pin ON users (pin_hash) WHERE pin_hash != ''"])
  users.listRule = CONNECTE
  users.viewRule = CONNECTE
  users.createRule = null
  users.updateRule = null
  users.deleteRule = null
  users.passwordAuth.enabled = false
  app.save(users)

  // Une installation = une famille : tout est partagé entre les comptes ; seul le créateur supprime.
  const partage = {
    lire: CONNECTE,
    creer: `${CONNECTE} && @request.body.proprietaire = @request.auth.id`,
    modifier: `${CONNECTE} && @request.body.proprietaire:isset = false`,
    supprimer: "proprietaire = @request.auth.id || @request.auth.admin = true",
  }

  const univers = collection("hist_univers", [
    lien("proprietaire", users.id),
    texte("slug", 200), texte("nom", 200, { required: true }), texte("heros", 200), texte("public", 200),
    texte("style_image"), texte("description"), texte("style_en"), texte("source", 200), texte("store", 200),
    texte("style_fiches"), texte("style_fiches_en"),
    image("couverture", ["160x160"]),
  ], partage, ["CREATE UNIQUE INDEX idx_hist_univers_slug ON hist_univers (slug)"])

  const fiches = collection("hist_fiches", [
    lien("proprietaire", users.id),
    lien("univers", univers.id, { required: true, cascadeDelete: true }),
    { name: "type", type: "select", maxSelect: 1, required: true, values: ["personnage", "lieu", "objet"] },
    texte("slug", 200), texte("nom", 200, { required: true }), texte("role"), texte("fiche_fr"), texte("prompt_en"),
    texte("consigne"), texte("consigne_fr"), texte("usage", 40), texte("image_job", 100),
    image("image", ["300x300"]),
  ], { ...partage, supprimer: CONNECTE })

  collection("hist_mes_univers", [
    lien("user", users.id, { required: true, cascadeDelete: true }),
    lien("univers", univers.id, { required: true, cascadeDelete: true }),
  ], {
    lire: "user = @request.auth.id", creer: `${CONNECTE} && @request.body.user = @request.auth.id`,
    modifier: null, supprimer: "user = @request.auth.id",
  }, ["CREATE UNIQUE INDEX idx_hist_mes_univers ON hist_mes_univers (user, univers)"])

  const histoires = collection("hist_histoires", [
    lien("proprietaire", users.id),
    lien("univers", univers.id, { required: true, cascadeDelete: true }),
    { name: "mode", type: "select", maxSelect: 1, values: ["simple", "interactive"] },
    texte("titre", 300), texte("idee"), texte("annonce"), texte("description"), texte("couverture_en"),
    texte("couverture_job", 100), texte("ecran_titre_job", 100), texte("uuid", 100), texte("travail"), texte("erreur"),
    texte("voix", 100), texte("consigne_couverture"), texte("consigne_titre"),
    nombre("age"), nombre("nb_scenes"), nombre("version"), nombre("recits"), nombre("vitesse"),
    lien("fiches", fiches.id, { maxSelect: 999 }),
    { name: "plan", type: "json", maxSize: 2000000 },
    { name: "defi", type: "json", maxSize: 5000 },
    { name: "references_couverture", type: "json", maxSize: 5000 },
    image("couverture", ["160x160"]), image("ecran_titre"),
    { name: "pack", type: "file", maxSelect: 1, maxSize: 209715200 },
  ], partage)

  collection("hist_scenes", [
    lien("histoire", histoires.id, { required: true, cascadeDelete: true }),
    nombre("ordre"),
    texte("titre", 300), texte("texte", 20000), texte("prompt_en"), texte("consigne"), texte("image_job", 100),
    lien("fiches", fiches.id, { maxSelect: 999 }),
    { name: "references", type: "json", maxSize: 5000 },
    image("image"),
  ], { lire: CONNECTE, creer: CONNECTE, modifier: CONNECTE, supprimer: CONNECTE })
}, (app) => {
  for (const nom of ["hist_scenes", "hist_histoires", "hist_mes_univers", "hist_fiches", "hist_univers"]) {
    app.delete(app.findCollectionByNameOrId(nom))
  }
})
