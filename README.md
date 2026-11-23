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

Renseignez votre propre clé. Elle n’est jamais écrite dans le code.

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

## Lancement

Toujours depuis le dossier du projet, avec l’environnement virtuel activé :

```bash
streamlit run app.py
```

Streamlit affiche une adresse locale, en général `http://localhost:8501`.

## Utilisation

1. Saisissez le thème de l’exposé.
2. Choisissez le public, la durée, le nombre de pages et la langue.
3. Ajoutez, si besoin, des consignes supplémentaires.
4. Cliquez sur **Générer l’exposé**.
5. Relisez le titre, le sous-titre et le plan, puis téléchargez le fichier Word.
6. **Réinitialiser** efface le formulaire et le dernier document généré.

Le document contient une page de garde, un sommaire, l’introduction, les sections, la conclusion et les sources. Le nombre de pages demandé vise le corps du texte. La page de garde, le sommaire et les sources s’y ajoutent. Les titres fixes de la mise en page restent en français ; le texte rédigé suit la langue choisie.

## Vérification

Le texte généré peut contenir des oublis, des simplifications ou des sources imprécises. Avant de rendre ou de présenter l’exposé :

- relisez chaque affirmation ;
- contrôlez les chiffres et les définitions ;
- ouvrez les liens et remplacez ceux qui sont vides ou inexacts ;
- n’ajoutez une citation entre guillemets que si vous l’avez retrouvée dans la source.

## Tests

Les tests ne contactent pas l’API OpenAI.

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
tests/                  Validation, mise en page et parcours de l'interface
```

## Limites de cette version

Pas de comptes utilisateurs, pas de base de données, pas d’historique. Chaque génération est indépendante et le fichier reste dans votre navigateur jusqu’au téléchargement.
