# Expo Presto

Un thème. Un exposé. Presto.

Expo Presto est un générateur d’exposés au format Word. Vous indiquez un thème, le public, la durée, le nombre de pages et la langue. L’application demande un plan rédigé à l’API OpenAI, vérifie la structure de la réponse, puis propose un fichier `.docx` à télécharger.

Le contenu produit par l’IA doit être relu. Les sources sont des pistes à vérifier, pas des références garanties.

## Prérequis

- Python 3.11 ou plus récent
- Un compte OpenAI avec une clé API et une facturation active

## Installation

Depuis le dossier du projet :

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Sous Windows PowerShell :

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configuration

Copiez le fichier d’exemple, puis ouvrez `.env` :

```bash
cp .env.example .env
```

Sous Windows :

```powershell
copy .env.example .env
```

Renseignez votre propre clé. Elle n’est jamais écrite dans le code. Le fichier `.env` est lu à côté de `app.py`. Si l’une de ces variables est déjà définie dans le terminal, elle prend le pas sur le fichier.

```env
OPENAI_API_KEY=sk-...
OPENAI_MODEL=
```

`OPENAI_MODEL` est facultatif. S’il est vide, l’application utilise `gpt-6.2-sol`.

### Obtenir une clé API

1. Créez ou ouvrez un compte sur [platform.openai.com](https://platform.openai.com/).
2. Activez la facturation du compte si ce n’est pas déjà fait. Un appel API est refusé sans moyen de paiement.
3. Ouvrez [API keys](https://platform.openai.com/api-keys).
4. Créez une clé secrète et copiez-la une seule fois.
5. Collez-la dans `.env` après `OPENAI_API_KEY=`, sans guillemets et sans espace.
6. Conservez ce fichier en local. Il est ignoré par Git.

Si vous modifiez `.env` pendant que l’application tourne, arrêtez-la puis relancez-la.

### Erreur 429

OpenAI répond `429 Too Many Requests` quand le compte ne peut pas traiter l’appel. Expo Presto affiche alors le détail renvoyé par l’API.

- Le détail parle de quota ou de facturation : le solde est à zéro. Une carte enregistrée sans crédit produit la même erreur. Ouvrez [la page de facturation](https://platform.openai.com/settings/organization/billing), ajoutez du crédit, attendez quelques minutes, puis relancez la génération.
- Le détail parle d’une limite de débit : attendez une minute et réessayez. Vous pouvez aussi réduire le nombre de pages, ou choisir un autre modèle avec `OPENAI_MODEL`.

L’appel refusé n’est pas rejoué. Un succès apparaît dans le terminal comme une seule ligne `HTTP/1.1 200 OK`.

## Lancement

Toujours depuis le dossier du projet, avec l’environnement virtuel activé :

```bash
streamlit run app.py
```

Streamlit affiche une adresse locale, en général `http://localhost:8501`.

## Utilisation

1. Saisissez le thème de l’exposé.
2. Choisissez le public, la durée (de 1 à 90 minutes), le nombre de pages (de 1 à 20) et la langue.
3. Choisissez le format : Word, PowerPoint, ou les deux.
4. Choisissez le niveau de détail : simple, standard ou détaillé.
5. Cochez, si besoin, les notes de l’orateur, les sources récentes et fiables, les illustrations, et la copie dans `exports/`.
6. Ajoutez, si besoin, des consignes supplémentaires.
7. Cliquez sur **Générer l’exposé**.
8. Relisez le titre, le sous-titre et le plan, puis téléchargez le ou les fichiers.
9. **Réinitialiser** efface le formulaire et le dernier document généré.

Le document Word commence par le titre, puis le plan, l’introduction, les parties, la conclusion et la bibliographie.

Le plan non plus n’est pas fixe. Sans plan saisi, l’exposé en propose un, entre 3 et 6 parties, selon le thème. Si vous en avez déjà un, écrivez un titre par ligne dans **Plan imposé**, et une sous-partie avec un tiret. Ces titres sont repris tels quels.

La numérotation des parties et des sous-parties se choisit comme une liste Word : 1. 2. 3., I. II. III., A. B. C., a. b. c., 1.1  1.2, ou sans numéro.

Les notes de l’orateur figurent toujours dans le Word. Si vous cochez l’option, elles sont aussi placées à côté du texte et dans le volet de notes de PowerPoint. Les sources restent des pistes à vérifier avant utilisation : l’application ne garantit ni la date ni le lien.

L’option **Inclure des illustrations** cherche jusqu’à quatre images sur Wikimedia Commons. La recherche utilise les mots importants des sous-parties et du texte, puis le titre de la partie, puis le thème. Le titre complet d’une phrase n’est pas envoyé tel quel : « Introduction à la photosynthèse » est cherché comme « photosynthèse ». Seules les images libres (domaine public, CC0, CC BY, CC BY-SA, GFDL) sont retenues. La source, la licence et l’auteur sont indiqués sous l’image. Si aucune image ne convient, le texte reste téléchargeable et l’interface le signale. Vérifiez que l’image correspond bien au propos.

### Modèle Word

Si un fichier `modele_expose.docx` est placé à côté de `app.py`, il sert de base au `.docx` : styles, marges et pied de page déjà présents sont conservés, puis le contenu de l’exposé est ajouté. Le titre de l’exposé est ajouté au pied de page s’il n’y figure pas.

Sans ce fichier, Expo Presto compose le document en Times New Roman, avec des marges de 2,5 cm et un interligne de 1,15. Le titre figure en tête de page.

Le modèle doit être un vrai document Word, de préférence avec les styles standard (Titre, Titre 1, Titre 2, Titre 3, Normal, Liste à puces). S’il est illisible, l’interface le dit et le document Word n’est pas produit.

### Copies locales

L’option « Enregistrer une copie dans exports/ » écrit le fichier dans le dossier `exports/` du projet, avec la date dans le nom. Ce dossier ne remplace pas le téléchargement. Il est ignoré par Git.

## Vérification

Le texte généré peut contenir des oublis, des simplifications ou des sources imprécises. Avant de rendre ou de présenter l’exposé :

- relisez chaque affirmation ;
- contrôlez les chiffres et les définitions ;
- ouvrez les liens et remplacez ceux qui sont vides ou inexacts ;
- n’ajoutez une citation entre guillemets que si vous l’avez retrouvée dans la source.

## Tests

Les tests ne contactent pas l’API OpenAI. Lancez-les avec l’environnement virtuel activé :

```bash
pytest
```

## Structure

```text
app.py                  Interface Streamlit
core/config.py          Variables d'environnement
core/ai.py              Appel OpenAI et prompt
core/schemas.py         Validation Pydantic
core/docx_generator.py  Fichier Word
core/pptx_generator.py  Diaporama PowerPoint
core/images.py          Illustrations optionnelles
tests/                  Validation, mise en page et parcours de l'interface
```

## Limites de cette version

Pas de comptes utilisateurs et pas de base de données. Chaque génération est indépendante. Le téléchargement reste proposé dans le navigateur. Une copie n’est écrite dans `exports/` que si l’option est cochée.
