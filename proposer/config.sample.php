<?php
// Copier ce fichier en config.php (sur l'hébergement, JAMAIS dans GitHub) et le remplir.
return [
  // Boîtes qui reçoivent les propositions (une ou plusieurs adresses)
  'destinataire' => ['adresse-1@exemple.fr', 'adresse-2@exemple.fr'],
  // Expéditeur technique : doit être une adresse du domaine hébergé chez OVH
  'expediteur'   => 'formulaire@exemple.fr',
  // Titre affiché sur la page (neutre)
  'titre'        => 'Proposer un événement',
  // Phrase d'intro affichée sous le titre (neutre)
  'intro'        => 'Vous organisez un événement à Carantec ou dans les environs ? Renseignez le formulaire : il sera vérifié avant toute publication.',
];
