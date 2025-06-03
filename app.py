from flask import Flask, render_template, jsonify, request
import requests
from bs4 import BeautifulSoup
import re
import os

app = Flask(__name__)

@app.route('/')
def hello_world():
    return render_template('home.html')

@app.route('/current-roster')
def current_roster():
    roster = scrape_roster()
    return render_template('current_roster.html', roster=roster)

@app.route('/all-time-players')
def all_time_players():
    players = scrape_all_time_players()
    return render_template('all_time_players.html', players=players)

@app.route('/visuals')
def visuals():
    players = scrape_all_time_players()
    
    # Calculate statistics in Python instead of Jinja2
    total_points = sum(player['points'] for player in players)
    total_goals = sum(player['goals'] for player in players)
    total_assists = sum(player['assists'] for player in players)
    total_games = sum(player['gp'] for player in players)
    
    # Calculate milestones
    players_100_plus = len([p for p in players if p['points'] >= 100])
    players_200_plus = len([p for p in players if p['points'] >= 200])
    players_50_goals = len([p for p in players if p['goals'] >= 50])
    players_50_assists = len([p for p in players if p['assists'] >= 50])
    
    # Calculate averages
    avg_ppg = total_points / len(players) if len(players) > 0 else 0
    avg_career_length = total_games / len(players) if len(players) > 0 else 0
    goals_assists_ratio = total_goals / total_assists if total_assists > 0 else 0
    
    stats = {
        'total_points': total_points,
        'total_goals': total_goals,
        'total_assists': total_assists,
        'total_games': total_games,
        'players_100_plus': players_100_plus,
        'players_200_plus': players_200_plus,
        'players_50_goals': players_50_goals,
        'players_50_assists': players_50_assists,
        'avg_ppg': avg_ppg,
        'avg_career_length': avg_career_length,
        'goals_assists_ratio': goals_assists_ratio
    }
    
    return render_template('visuals.html', players=players, stats=stats)

@app.route('/all-time-record')
def all_time_record():
    games = scrape_all_time_record()
    return render_template('all_time_record.html', games=games)

@app.route('/history')
def history():
    return render_template('history.html')

@app.route('/schedule')
def schedule():
    return render_template('schedule.html')

@app.route('/comparison')
def comparison():
    players = scrape_all_time_players()
    return render_template('comparison.html', players=players)

@app.route('/api/compare-players')
def compare_players():
    player1_name = request.args.get('player1')
    player2_name = request.args.get('player2')
    
    if not player1_name or not player2_name:
        return jsonify({'error': 'Both players must be specified'})
    
    players = scrape_all_time_players()
    
    # Find the two players
    player1 = next((p for p in players if p['name'] == player1_name), None)
    player2 = next((p for p in players if p['name'] == player2_name), None)
    
    if not player1 or not player2:
        return jsonify({'error': 'One or both players not found'})
    
    # Get top 5 players in each category
    top5_goals = sorted(players, key=lambda x: x['goals'], reverse=True)[:5]
    top5_assists = sorted(players, key=lambda x: x['assists'], reverse=True)[:5]
    top5_points = sorted(players, key=lambda x: x['points'], reverse=True)[:5]
    top5_gp = sorted(players, key=lambda x: x['gp'], reverse=True)[:5]
    
    # Calculate rankings for each player
    def get_player_rank(player, players_list, stat):
        sorted_players = sorted(players_list, key=lambda x: x[stat], reverse=True)
        return next((i+1 for i, p in enumerate(sorted_players) if p['name'] == player['name']), len(players_list))
    
    player1['goals_rank'] = get_player_rank(player1, players, 'goals')
    player1['assists_rank'] = get_player_rank(player1, players, 'assists')
    player1['points_rank'] = get_player_rank(player1, players, 'points')
    player1['gp_rank'] = get_player_rank(player1, players, 'gp')
    
    player2['goals_rank'] = get_player_rank(player2, players, 'goals')
    player2['assists_rank'] = get_player_rank(player2, players, 'assists')
    player2['points_rank'] = get_player_rank(player2, players, 'points')
    player2['gp_rank'] = get_player_rank(player2, players, 'gp')
    
    comparison_data = {
        'player1': player1,
        'player2': player2,
        'top5': {
            'goals': top5_goals,
            'assists': top5_assists,
            'points': top5_points,
            'gp': top5_gp
        },
        'total_players': len(players)
    }
    
    return jsonify(comparison_data)

def scrape_roster():
    url = "https://www.collegehockeynews.com/reports/roster/Boston-University/10"
    response = requests.get(url)
    soup = BeautifulSoup(response.content, 'html.parser')

    # Find the table containing the roster
    table = soup.find('table')  # Adjust the selector as needed

    roster = []

    for row in table.find_all('tr'):
        cols = row.find_all('td')
        if len(cols) >= 10:  # Ensure there are enough columns after skipping the first
            player_data = {
                'number': cols[1].text.strip() if len(cols) > 1 else 'N/A',  # Skip the first column
                'name': cols[2].text.strip() if len(cols) > 2 else 'N/A',
                'year': cols[3].text.strip() if len(cols) > 3 else 'N/A',
                'position': cols[4].text.strip() if len(cols) > 4 else 'N/A',  # Added position
                'height': cols[5].text.strip() if len(cols) > 5 else 'N/A',
                'weight': cols[6].text.strip() if len(cols) > 6 else 'N/A',
                'dob': cols[7].text.strip() if len(cols) > 7 else 'N/A',
                'hometown': cols[8].text.strip() if len(cols) > 8 else 'N/A',
                'last_team': cols[9].text.strip() if len(cols) > 9 else 'N/A',
                'nhl_draft': cols[10].text.strip() if len(cols) > 10 else 'N/A',
            }
            roster.append(player_data)

    return roster

def scrape_all_time_players():
    url = "https://www.buhockeystats.com/players"
    response = requests.get(url)
    soup = BeautifulSoup(response.content, 'html.parser')

    players = []
    table = soup.find('table')  # Adjust the selector as needed

    for row in table.find_all('tr')[1:]:  # Skip header row
        cols = row.find_all('td')
        player_data = {
            'name': cols[0].text.strip(),
            'career': cols[1].text.strip(),
            'gp': int(cols[2].text.strip()) if cols[2].text.strip().isdigit() else 0,
            'goals': int(cols[3].text.strip()) if cols[3].text.strip().isdigit() else 0,
            'assists': int(cols[4].text.strip()) if cols[4].text.strip().isdigit() else 0,
            'points': int(cols[5].text.strip()) if cols[5].text.strip().isdigit() else 0,
            'pens': int(cols[6].text.strip()) if cols[6].text.strip().isdigit() else 0,
            'pim': int(cols[7].text.strip()) if cols[7].text.strip().isdigit() else 0,
        }
        players.append(player_data)

    return players

def scrape_all_time_record():
    url = "https://www.buhockeystats.com/records"
    response = requests.get(url)
    soup = BeautifulSoup(response.content, 'html.parser')

    games = []
    table = soup.find('table')

    if table:
        for row in table.find_all('tr')[1:]:  # Skip header row
            cols = row.find_all('td')
            if len(cols) >= 3:
                date = cols[0].text.strip()
                opponent = cols[1].text.strip()
                result = cols[2].text.strip()
                
                # Parse the result to extract BU score and opponent score
                result_match = re.match(r'([WLT])(\d+)-(\d+)', result)
                if result_match:
                    result_type = result_match.group(1)  # W, L, or T
                    bu_score = int(result_match.group(2))
                    opp_score = int(result_match.group(3))
                    
                    game_data = {
                        'date': date,
                        'opponent': opponent,
                        'result': result,
                        'result_type': result_type,
                        'bu_score': bu_score,
                        'opp_score': opp_score,
                        'venue': cols[3].text.strip() if len(cols) > 3 else '',
                        'tournament': cols[4].text.strip() if len(cols) > 4 else '',
                    }
                    games.append(game_data)

    return games

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False) 