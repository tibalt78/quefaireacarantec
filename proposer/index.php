<?php
declare(strict_types=1);
header('X-Frame-Options: DENY');
header('Referrer-Policy: no-referrer');
header('X-Robots-Tag: noindex, nofollow');

$cfg = is_file(__DIR__ . '/config.php') ? require __DIR__ . '/config.php' : [];
$titre = $cfg['titre'] ?? 'Proposer un événement';
$intro = $cfg['intro'] ?? '';
$h = fn(string $s): string => htmlspecialchars($s, ENT_QUOTES, 'UTF-8');

$erreurs = [];
$envoye = false;
$v = ['titre'=>'','date'=>'','heure'=>'','fin'=>'','lieu'=>'','orga'=>'','tarif'=>'','descr'=>'','nom'=>'','email'=>'','tel'=>''];

function nettoyer(string $s, int $max): string {
  $s = trim(str_replace("\0", '', $s));
  return mb_substr($s, 0, $max);
}
function entete(string $s): string { return preg_replace('/[\r\n]+/', ' ', $s); }

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
  foreach ($v as $k => $_) { $v[$k] = nettoyer((string)($_POST[$k] ?? ''), $k === 'descr' ? 1500 : 200); }

  // Anti-spam : champ piège + délai minimal de remplissage + limite par adresse IP
  $piege = (string)($_POST['site_web'] ?? '');
  $t0 = (int)($_POST['t'] ?? 0);
  $ip = hash('sha256', ($_SERVER['REMOTE_ADDR'] ?? '') . 'sel-formulaire');
  $dossier = __DIR__ . '/data';
  if (!is_dir($dossier)) { @mkdir($dossier, 0750, true); }
  $fichierLimite = $dossier . '/limite.json';
  $limite = is_file($fichierLimite) ? (json_decode((string)file_get_contents($fichierLimite), true) ?: []) : [];
  $maintenant = time();
  $limite = array_filter($limite, fn($l) => is_array($l) && $maintenant - end($l) < 3600);
  $essais = $limite[$ip] ?? [];
  if ($piege !== '' || ($maintenant - $t0) < 5 || count($essais) >= 5) {
    // On répond comme si tout allait bien pour ne rien apprendre aux robots
    $envoye = true;
  } else {
    if ($v['titre'] === '') $erreurs[] = "Indiquez le nom de l'événement.";
    if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $v['date']) || !checkdate((int)substr($v['date'],5,2), (int)substr($v['date'],8,2), (int)substr($v['date'],0,4))) $erreurs[] = "Indiquez une date valide.";
    foreach (['heure','fin'] as $k) { if ($v[$k] !== '' && !preg_match('/^([01]\d|2[0-3]):[0-5]\d$/', $v[$k])) { $erreurs[] = "Indiquez une heure valide."; break; } }
    if ($v['lieu'] === '') $erreurs[] = "Indiquez le lieu.";
    if ($v['orga'] === '') $erreurs[] = "Indiquez l'organisateur (association, commerce…).";
    if (!filter_var($v['email'], FILTER_VALIDATE_EMAIL)) $erreurs[] = "Indiquez une adresse e-mail valide, pour pouvoir vous répondre.";
    if (empty($_POST['accord'])) $erreurs[] = "Cochez la case d'accord (diffusion de l'événement et utilisation de vos coordonnées).";

    // Affiche facultative (image ou PDF, 5 Mo max)
    $piece = null;
    if (!empty($_FILES['affiche']['name']) && $_FILES['affiche']['error'] !== UPLOAD_ERR_NO_FILE) {
      $f = $_FILES['affiche'];
      $types = ['image/jpeg'=>'jpg','image/png'=>'png','application/pdf'=>'pdf'];
      $mime = $f['error'] === UPLOAD_ERR_OK ? (new finfo(FILEINFO_MIME_TYPE))->file($f['tmp_name']) : '';
      if ($f['error'] !== UPLOAD_ERR_OK || $f['size'] > 5*1024*1024 || !isset($types[$mime])) {
        $erreurs[] = "L'affiche doit être une image JPG/PNG ou un PDF de 5 Mo maximum.";
      } else {
        $piece = ['nom' => 'affiche.' . $types[$mime], 'mime' => $mime, 'donnees' => file_get_contents($f['tmp_name'])];
      }
    }

    if (!$erreurs) {
      $dest = $cfg['destinataire'] ?? '';
      if (is_array($dest)) { $dest = implode(', ', array_filter(array_map('trim', $dest))); }
      $exp  = $cfg['expediteur'] ?? '';
      if ($dest === '' || $exp === '') {
        $erreurs[] = "Le formulaire n'est pas encore configuré. Merci de réessayer plus tard.";
      } else {
        $date = DateTime::createFromFormat('Y-m-d', $v['date']);
        $lignes = [
          "Événement : {$v['titre']}",
          "Date : " . $date->format('d/m/Y') . ($v['heure'] !== '' ? " à {$v['heure']}" : '') . ($v['fin'] !== '' ? " (fin : {$v['fin']})" : ''),
          "Lieu : {$v['lieu']}",
          "Organisateur : {$v['orga']}",
          "Tarif (indiqué par l'organisateur) : " . ($v['tarif'] !== '' ? $v['tarif'] : 'non précisé'),
          "",
          "Description :",
          $v['descr'] !== '' ? $v['descr'] : '(aucune)',
          "",
          "Contact : " . ($v['nom'] !== '' ? $v['nom'] . ' — ' : '') . $v['email'] . ($v['tel'] !== '' ? ' — ' . $v['tel'] : ''),
          $piece ? "Affiche jointe : oui" : "Affiche jointe : non",
        ];
        $corps = implode("\r\n", $lignes);
        $sujet = '=?UTF-8?B?' . base64_encode('Proposition d\'événement : ' . entete($v['titre'])) . '?=';
        $entetes = ["From: " . entete($exp), "Reply-To: " . entete($v['email']), "MIME-Version: 1.0"];
        if ($piece) {
          $b = 'b' . bin2hex(random_bytes(8));
          $entetes[] = "Content-Type: multipart/mixed; boundary=\"$b\"";
          $msg = "--$b\r\nContent-Type: text/plain; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n" . chunk_split(base64_encode($corps))
               . "--$b\r\nContent-Type: {$piece['mime']}; name=\"{$piece['nom']}\"\r\nContent-Transfer-Encoding: base64\r\nContent-Disposition: attachment; filename=\"{$piece['nom']}\"\r\n\r\n" . chunk_split(base64_encode($piece['donnees']))
               . "--$b--";
        } else {
          $entetes[] = "Content-Type: text/plain; charset=UTF-8";
          $entetes[] = "Content-Transfer-Encoding: base64";
          $msg = chunk_split(base64_encode($corps));
        }
        if (@mail($dest, $sujet, $msg, implode("\r\n", $entetes), '-f' . $exp)) {
          $envoye = true;
          $essais[] = $maintenant;
          $limite[$ip] = $essais;
          @file_put_contents($fichierLimite, json_encode($limite), LOCK_EX);
        } else {
          $erreurs[] = "L'envoi a échoué. Merci de réessayer dans quelques minutes.";
        }
      }
    }
  }
}
?><!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title><?= $h($titre) ?></title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f6f6f4;color:#222;font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:620px;margin:0 auto;padding:22px 16px 48px}
h1{font-size:26px;margin:8px 0 6px}
.intro{color:#555;margin:0 0 18px}
label{display:block;font-weight:600;margin:14px 0 4px}
.aide{font-weight:400;color:#666;font-size:13px}
input,textarea{width:100%;padding:11px 12px;border:1px solid #bbb;border-radius:8px;font:inherit;background:#fff}
textarea{min-height:110px;resize:vertical}
.deux{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.trois{display:grid;grid-template-columns:1.5fr 1fr 1fr;gap:12px}
.case{display:flex;gap:10px;align-items:flex-start;font-weight:400;margin-top:18px}
.case input{width:auto;margin-top:5px}
button{margin-top:20px;width:100%;padding:13px;border:0;border-radius:8px;background:#2f6f8f;color:#fff;font:600 16px system-ui;cursor:pointer}
.err{background:#fdecea;border:1px solid #e5a29b;border-radius:8px;padding:10px 14px;margin:12px 0}
.ok{background:#e9f6ec;border:1px solid #9fd0a9;border-radius:8px;padding:16px;margin:18px 0}
.pot{position:absolute;left:-9999px;height:0;overflow:hidden}
.pied{color:#666;font-size:13px;margin-top:22px}
</style>
</head>
<body><div class="wrap">
<h1><?= $h($titre) ?></h1>
<?php if ($envoye): ?>
  <div class="ok"><b>Merci, votre proposition a bien été envoyée.</b><br>Elle sera vérifiée avant publication ; nous vous répondrons à l'adresse indiquée si une précision est nécessaire.</div>
<?php else: ?>
  <?php if ($intro !== ''): ?><p class="intro"><?= $h($intro) ?></p><?php endif; ?>
  <?php if ($erreurs): ?><div class="err"><?php foreach ($erreurs as $e) echo '• ' . $h($e) . '<br>'; ?></div><?php endif; ?>
  <form method="post" enctype="multipart/form-data" autocomplete="on">
    <input type="hidden" name="t" value="<?= time() ?>">
    <div class="pot" aria-hidden="true"><label>Ne pas remplir <input type="text" name="site_web" tabindex="-1" autocomplete="off"></label></div>

    <label for="titre">Nom de l'événement *</label>
    <input id="titre" name="titre" required maxlength="200" value="<?= $h($v['titre']) ?>">

    <div class="trois">
      <div><label for="date">Date *</label><input id="date" type="date" name="date" required value="<?= $h($v['date']) ?>"></div>
      <div><label for="heure">Début <span class="aide">(facultatif)</span></label><input id="heure" type="time" name="heure" value="<?= $h($v['heure']) ?>"></div>
      <div><label for="fin">Fin <span class="aide">(facultatif)</span></label><input id="fin" type="time" name="fin" value="<?= $h($v['fin']) ?>"></div>
    </div>

    <label for="lieu">Lieu *</label>
    <input id="lieu" name="lieu" required maxlength="200" placeholder="Salle, adresse, commune" value="<?= $h($v['lieu']) ?>">

    <label for="orga">Organisateur *</label>
    <input id="orga" name="orga" required maxlength="200" placeholder="Association, commerce, particulier…" value="<?= $h($v['orga']) ?>">

    <label for="tarif">Tarif <span class="aide">(facultatif — uniquement si vous en êtes certain)</span></label>
    <input id="tarif" name="tarif" maxlength="200" placeholder="Ex. : 10 € adulte / 5 € enfant, ou gratuit" value="<?= $h($v['tarif']) ?>">

    <label for="descr">Description <span class="aide">(facultatif)</span></label>
    <textarea id="descr" name="descr" maxlength="1500"><?= $h($v['descr']) ?></textarea>

    <label for="affiche">Affiche <span class="aide">(facultatif — JPG, PNG ou PDF, 5 Mo max)</span></label>
    <input id="affiche" type="file" name="affiche" accept="image/jpeg,image/png,application/pdf">

    <label for="nom">Votre nom <span class="aide">(facultatif)</span></label>
    <input id="nom" name="nom" maxlength="200" value="<?= $h($v['nom']) ?>">

    <div class="deux">
      <div><label for="email">E-mail *</label><input id="email" type="email" name="email" required maxlength="200" value="<?= $h($v['email']) ?>"></div>
      <div><label for="tel">Téléphone <span class="aide">(facultatif)</span></label><input id="tel" type="tel" name="tel" maxlength="30" value="<?= $h($v['tel']) ?>"></div>
    </div>

    <label class="case"><input type="checkbox" name="accord" value="1" required> <span>J'accepte que les informations de mon événement (hors données personnelles) soient diffusées : site, réseaux sociaux et autres supports d'information. Mes coordonnées ne servent qu'à traiter cette proposition et à me répondre ; elles ne sont pas diffusées.</span></label>

    <button type="submit">Envoyer ma proposition</button>
  </form>
  <p class="pied">Les propositions sont vérifiées avant publication. Un événement dont la date n'est pas confirmée ne sera pas publié.</p>
<?php endif; ?>
</div>
<!-- Compteur de visites GoatCounter (sans cookies) -->
<script data-goatcounter="https://quefaireacarantec.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</body>
</html>
