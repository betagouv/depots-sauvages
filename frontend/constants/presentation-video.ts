import { PRESENTATION_VIDEO_EMBED_URL } from '@/services/config'

export interface TranscriptEntry {
  speaker?: string
  text: string
}

// Peer-to-peer is on by default on the host and would expose visitors' IP addresses to each other.
const PLAYER_OPTIONS = new URLSearchParams({
  p2p: '0',
  warningTitle: '0',
  title: '0',
  peertubeLink: '0',
})

export const PRESENTATION_VIDEO = {
  anchorId: 'video-presentation',
  src: PRESENTATION_VIDEO_EMBED_URL ? `${PRESENTATION_VIDEO_EMBED_URL}?${PLAYER_OPTIONS}` : '',
  title:
    "Stop Dépôt Sauvage présenté par les gendarmes du Commandement pour l'environnement et la santé - CESAN",
  duration: '2 min',
  transcript: [
    {
      speaker: 'Capitaine Frédérique Engelvin',
      text: "Bonjour, je suis la capitaine Frédérique Engelvin. Je suis affectée au Commandement pour l'environnement et la santé et je suis en charge particulièrement, avec mon camarade, le capitaine Arthur Ribeiro, de l'accompagnement des élus.",
    },
    {
      text: "Pour lutter contre les dépôts sauvages, le maire peut mettre en œuvre la procédure administrative, mais peut également déposer plainte pour la mise en œuvre d'une procédure judiciaire.",
    },
    {
      text: "Lorsque l'auteur est identifié ou que des éléments permettent de l'identifier, nous encourageons les maires à mettre en œuvre leur pouvoir administratif. Et donc cette procédure, qui avec notre outil est assez simple, rapide et qui permet surtout de recouvrer le montant de l'amende au bénéfice de la commune.",
    },
    {
      speaker: 'Capitaine Arthur Ribeiro',
      text: "L'agent peut engager une nouvelle procédure depuis l'écran d'accueil en cliquant ici. Il se retrouve sur un formulaire de l'ordre de cinq minutes pour remplir les informations relatives au dépôt. La constatation.",
    },
    {
      text: "Ça lui permet de générer automatiquement les pièces du dossier nécessaires pour la procédure, et il retrouve dans le tableau de bord l'ensemble des dossiers qu'il a à traiter, à quelle étape ils sont, et on retrouve notamment en fin de procédure, le montant de l'amende à déterminer.",
    },
    {
      text: "On fournit un calculateur d'amende qui permet, en quelques clics, de savoir le montant de l'amende correspondant à la gravité de l'infraction, et on accompagne ensuite l'agent et le maire jusqu'au recouvrement de l'amende, et donc, à la fin du dossier de dépôts sauvages.",
    },
    {
      speaker: 'Capitaine Frédérique Engelvin',
      text: "Pour identifier l'auteur d'un dépôt sauvage, évidemment, rechercher dans le dépôt même si des indices permettent de remonter à son auteur, mais également l'utilisation des caméras de vidéoprotection que la commune peut avoir mis en place sur autorisation préfectorale, c'est un bon moyen d'identification.",
    },
  ] as TranscriptEntry[],
}
