<?php
// Copier ce fichier en config.php (sur l'hébergement, JAMAIS dans GitHub) et le remplir.
return [
  // Boîte qui reçoit les propositions (adresse neutre, sans lien avec le site)
  'destinataire' => 'adresse-neutre@exemple.fr',
  // Expéditeur technique : doit être une adresse du domaine hébergé chez OVH
  'expediteur'   => 'formulaire@exemple.fr',
  // Titre affiché sur la page (neutre)
  'titre'        => 'Proposer un événement',
  // Phrase d'intro affichée sous le titre (neutre)
  'intro'        => 'Vous organisez un événement à Carantec ou dans les environs ? Renseignez le formulaire : il sera vérifié avant toute publication.',
];
