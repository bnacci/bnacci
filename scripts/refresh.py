"""Update only the marked sections, using public project data."""
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
from datetime import datetime, timezone

projects = {
    'LocDev': 'trbros/locdev',
    'Lyrius': 'bnacci/lyrius-releases',
    'Named Routes': 'trbros/named-routes',
    'makevid': 'bnacci/makevid',
    'Gamio': 'bnacci/gamio',
    'XP Level System': 'bnacci/xp-level-system',
}
packages = {'Named Routes': '@triooo/named-routes', 'makevid': '@triooo/makevid',
            'XP Level System': 'xp-level-system'}


def get(url):
    headers = {'User-Agent': 'bnacci-profile'}
    if url.startswith('https://api.github.com/'):
        headers['Authorization'] = 'Bearer ' + os.environ['GH_TOKEN']
    with urlopen(Request(url, headers=headers), timeout=15) as response:
        return json.load(response)


def release(name, repo):
    if name in packages:
        package = packages[name]
        data = get('https://registry.npmjs.org/' + quote(package, safe='@'))
        version = data['dist-tags']['latest']
        return data['time'][version], version, f'https://www.npmjs.com/package/{package}/v/{quote(version)}'
    if name == 'Gamio':
        versions = get('https://repo.packagist.org/p2/bnacci/gamio.json')['packages'][repo]
        item = next((v for v in versions if re.fullmatch(r'v?[0-9.]+', v['version'])), None)
        if item:
            return item['time'], item['version'], 'https://packagist.org/packages/bnacci/gamio'
        return
    items = get(f'https://api.github.com/repos/{repo}/releases')
    stable = [r for r in items if not r['draft'] and not r['prerelease']]
    if stable:
        item = max(stable, key=lambda r: r['published_at'])
        tag = item['tag_name']
        return item['published_at'], tag, f'https://github.com/{repo}/releases/tag/{quote(tag, safe="")}'


def replace(text, key, value):
    start, end = (f'<!-- {key}:{suffix} -->' for suffix in ['start', 'end'])
    assert text.count(start) == text.count(end) == 1
    return text.split(start)[0] + start + '\n' + value + '\n' + end + text.split(end)[1]


def main():
    path = Path('README.md')
    text = path.read_text()
    rows = []
    stars = forks = 0
    for name, repo in projects.items():
        data = get(f'https://api.github.com/repos/{repo}')
        stars += data['stargazers_count']
        forks += data['forks_count']
        try:
            item = release(name, repo)
            if item:
                date, tag, url = item
                day = datetime.fromisoformat(date.replace('Z', '+00:00')).astimezone(timezone.utc).date()
                if re.fullmatch(r'[a-zA-Z0-9._+-]{1,64}', tag):
                    rows.append(f'| {day} | [{name}]({url}) | {tag} |')
        except (OSError, ValueError, KeyError, IndexError) as error:
            print(f'::warning::Could not load {name} release ({type(error).__name__})')
    if rows:
        table = '| Date | Project | Version |\n|:--|:--|:--|\n' + '\n'.join(sorted(rows, reverse=True))
        text = replace(text, 'releases', table)
    user = get('https://api.github.com/users/bnacci')
    stats = (f"**{user['public_repos']:,}** public repositories on @bnacci · "
             f"**{stars:,}** star{'s' if stars != 1 else ''} and **{forks:,}** fork{'s' if forks != 1 else ''} across the six featured repositories")
    if all(Path('assets/' + file).is_file() for file in ['snake.svg', 'snake-dark.svg']):
        stats += """

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/snake-dark.svg">
  <img src="assets/snake.svg" width="100%" alt="A snake following my GitHub contributions over the past year">
</picture>"""
    path.write_text(replace(text, 'stats', stats))


if __name__ == '__main__':
    main()
