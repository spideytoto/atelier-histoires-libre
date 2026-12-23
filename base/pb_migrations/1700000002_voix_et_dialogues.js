/// <reference path="../pb_data/types.d.ts" />
// Étapes repérées par une clé, dialogues (une voix par personnage) et voix enregistrées.
migrate((app) => {
  const ajouter = (nom, ...champs) => {
    const c = app.findCollectionByNameOrId(nom)
    for (const f of champs) c.fields.add(f)
    app.save(c)
  }
  const sons = (name, maxSelect) => new FileField({
    name, maxSelect, maxSize: 31457280,
    mimeTypes: ["audio/mpeg", "audio/wav", "audio/x-wav", "audio/ogg", "application/ogg", "audio/webm", "video/webm", "audio/mp4", "video/mp4",
      "audio/x-m4a", "audio/aac", "audio/flac", "audio/x-flac", "audio/amr", "video/3gpp", "audio/3gpp"],
  })
  // Voix du personnage quand il parle ; vide = celle du conteur. Hauteur en demi-tons, vitesse 1 = normale.
  ajouter("hist_fiches", new TextField({ name: "voix", max: 100 }), new NumberField({ name: "voix_hauteur" }), new NumberField({ name: "voix_vitesse" }))
  ajouter("hist_histoires", new BoolField({ name: "dialogues" }), sons("annonce_son", 1), new TextField({ name: "annonce_lue", max: 5000 }))
  ajouter("hist_scenes",
    new TextField({ name: "cle", max: 40 }),
    // [{ cle, qui (id de fiche, vide = conteur), texte }] ; vide = scène d'un seul bloc
    new JSONField({ name: "repliques", maxSize: 200000 }),
    // { clé de réplique ou "scene" : { fichier, texte lu } }
    new JSONField({ name: "enregistrements", maxSize: 200000 }),
    sons("sons", 99))
}, (app) => {
  const retirer = (nom, ...champs) => {
    const c = app.findCollectionByNameOrId(nom)
    for (const f of champs) c.fields.removeByName(f)
    app.save(c)
  }
  retirer("hist_fiches", "voix", "voix_hauteur", "voix_vitesse")
  retirer("hist_histoires", "dialogues", "annonce_son", "annonce_lue")
  retirer("hist_scenes", "cle", "repliques", "enregistrements", "sons")
})
