from flask import Flask, render_template, jsonify, request
import requests
from bs4 import BeautifulSoup
import re
import os
import logging
from flask_caching import Cache
from dotenv import load_dotenv
from functools import wraps

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)

# Configure caching (5-minute default, 1-hour for player data)
cache_config = {
    'CACHE_TYPE': os.getenv('CACHE_TYPE', 'simple'),
    'CACHE_DEFAULT_TIMEOUT': int(os.getenv('CACHE_DEFAULT_TIMEOUT', 300))
}
app.config.from_mapping(cache_config)
cache = Cache(app)

# Configuration URLs (can be overridden via .env)
ROSTER_URL = os.getenv('ROSTER_URL', 'https://www.collegehockeynews.com/reports/roster/Boston-University/10')
PLAYERS_URL = os.getenv('PLAYERS_URL', 'https://www.buhockeystats.com/players')
RECORDS_URL = os.getenv('RECORDS_URL', 'https://www.buhockeystats.com/records')

def handle_scraping_errors(fallback_value=None):
    """Decorator to handle scraping errors gracefully"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except requests.RequestException as e:
                logger.error(f"Network error in {func.__name__}: {e}")
                return fallback_value if fallback_value is not None else []
            except AttributeError as e:
                logger.error(f"Parsing error in {func.__name__} (HTML structure may have changed): {e}")
                return fallback_value if fallback_value is not None else []
            except Exception as e:
                logger.error(f"Unexpected error in {func.__name__}: {e}")
                return fallback_value if fallback_value is not None else []
        return wrapper
    return decorator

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
    goalies = scrape_all_time_goalies()
    return render_template('all_time_players.html', players=players, goalies=goalies)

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
    """API endpoint for player comparison with validation"""
    player1_name = request.args.get('player1', '').strip()
    player2_name = request.args.get('player2', '').strip()

    # Input validation
    if not player1_name or not player2_name:
        return jsonify({
            'error': 'Both players must be specified',
            'status': 'error'
        }), 400

    # Validate input length (prevent potential abuse)
    if len(player1_name) > 100 or len(player2_name) > 100:
        return jsonify({
            'error': 'Player names too long',
            'status': 'error'
        }), 400

    # Check if comparing the same player
    if player1_name.lower() == player2_name.lower():
        return jsonify({
            'error': 'Please select two different players',
            'status': 'error'
        }), 400

    try:
        players = scrape_all_time_players()

        if not players:
            return jsonify({
                'error': 'Unable to fetch player data. Please try again later.',
                'status': 'error'
            }), 503

        # Find the two players
        player1 = next((p for p in players if p['name'] == player1_name), None)
        player2 = next((p for p in players if p['name'] == player2_name), None)

        if not player1 or not player2:
            missing = []
            if not player1:
                missing.append(player1_name)
            if not player2:
                missing.append(player2_name)
            return jsonify({
                'error': f'Player(s) not found: {", ".join(missing)}',
                'status': 'error'
            }), 404
    except Exception as e:
        logger.error(f"Error in compare_players: {e}")
        return jsonify({
            'error': 'An error occurred while processing your request',
            'status': 'error'
        }), 500
    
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

@cache.cached(timeout=3600, key_prefix='roster')  # Cache for 1 hour
@handle_scraping_errors(fallback_value=[])
def scrape_roster():
    """Scrape current roster from College Hockey News"""
    logger.info("Scraping current roster...")
    response = requests.get(ROSTER_URL, timeout=10)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, 'html.parser')

    # Find the table containing the roster
    table = soup.find('table')
    if not table:
        logger.warning("No roster table found")
        return []

    roster = []
    for row in table.find_all('tr'):
        cols = row.find_all('td')
        if len(cols) >= 10:  # Ensure there are enough columns
            player_data = {
                'number': cols[1].text.strip() if len(cols) > 1 else 'N/A',
                'name': cols[2].text.strip() if len(cols) > 2 else 'N/A',
                'year': cols[3].text.strip() if len(cols) > 3 else 'N/A',
                'position': cols[4].text.strip() if len(cols) > 4 else 'N/A',
                'height': cols[5].text.strip() if len(cols) > 5 else 'N/A',
                'weight': cols[6].text.strip() if len(cols) > 6 else 'N/A',
                'dob': cols[7].text.strip() if len(cols) > 7 else 'N/A',
                'hometown': cols[8].text.strip() if len(cols) > 8 else 'N/A',
                'last_team': cols[9].text.strip() if len(cols) > 9 else 'N/A',
                'nhl_draft': cols[10].text.strip() if len(cols) > 10 else 'N/A',
            }
            roster.append(player_data)

    logger.info(f"Successfully scraped {len(roster)} players")
    return roster

@cache.cached(timeout=3600, key_prefix='all_time_players')  # Cache for 1 hour
@handle_scraping_errors(fallback_value=[])
def scrape_all_time_players():
    """Scrape all-time player statistics"""
    logger.info("Scraping all-time players...")
    response = requests.get(PLAYERS_URL, timeout=10)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, 'html.parser')

    players = []
    table = soup.find('table')
    if not table:
        logger.warning("No players table found")
        return []

    for row in table.find_all('tr')[1:]:  # Skip header row
        cols = row.find_all('td')
        if len(cols) >= 8:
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

    logger.info(f"Successfully scraped {len(players)} all-time players")
    return players

@cache.cached(timeout=3600, key_prefix='all_time_record')  # Cache for 1 hour
@handle_scraping_errors(fallback_value=[])
def scrape_all_time_record():
    """Scrape all-time game records"""
    logger.info("Scraping all-time game records...")
    response = requests.get(RECORDS_URL, timeout=10)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, 'html.parser')

    games = []
    table = soup.find('table')
    if not table:
        logger.warning("No records table found")
        return []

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

    logger.info(f"Successfully scraped {len(games)} game records")
    return games

def scrape_all_time_goalies():
    """Return BU all-time goalie statistics"""
    goalies = [
        {'name': 'Sydney Silberberg', 'career': '1925-29', 'gp': 23, 'mins': '-', 'ga': 38, 'gaa': '-', 'saves': '-', 'sv_pct': '-', 'w': 12, 'l': 6, 't': 2},
        {'name': 'Paul Kelley', 'career': '1951-53', 'gp': '-', 'mins': '-', 'ga': '-', 'gaa': '-', 'saves': '-', 'sv_pct': '-', 'w': '-', 'l': '-', 't': '-'},
        {'name': 'Henry Levin', 'career': '1955-58', 'gp': '-', 'mins': '-', 'ga': 7, 'gaa': '-', 'saves': 45, 'sv_pct': '0.865', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Bill Tansey', 'career': '1957-60', 'gp': 10, 'mins': '620.00', 'ga': 96, 'gaa': '9.29', 'saves': 618, 'sv_pct': '0.866', 'w': 7, 'l': 3, 't': 0},
        {'name': 'Ron Tanner', 'career': '1958-59', 'gp': 23, 'mins': '1360.00', 'ga': 73, 'gaa': '3.22', 'saves': 558, 'sv_pct': '0.884', 'w': 13, 'l': 8, 't': 2},
        {'name': 'Barry Urbanski', 'career': '1958-61', 'gp': 41, 'mins': '2480.00', 'ga': 166, 'gaa': '4.02', 'saves': 1408, 'sv_pct': '0.895', 'w': 22, 'l': 19, 't': 0},
        {'name': 'Glen Eberly', 'career': '1960-63', 'gp': 43, 'mins': '2550.00', 'ga': 198, 'gaa': '4.66', 'saves': 1471, 'sv_pct': '0.881', 'w': 14, 'l': 29, 't': 1},
        {'name': 'Bruce Plante', 'career': '1961-63', 'gp': 10, 'mins': '335.00', 'ga': 28, 'gaa': '5.01', 'saves': 144, 'sv_pct': '0.837', 'w': 0, 'l': 4, 't': 0},
        {'name': 'Chris Parlante', 'career': '1962-63', 'gp': 1, 'mins': '5.00', 'ga': 0, 'gaa': '0.00', 'saves': 0, 'sv_pct': '0.000', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Andy Fila', 'career': '1963-65', 'gp': 6, 'mins': '180.00', 'ga': 12, 'gaa': '4.00', 'saves': 69, 'sv_pct': '0.852', 'w': 0, 'l': 2, 't': 0},
        {'name': 'Jack Ferreira', 'career': '1963-66', 'gp': 78, 'mins': '4530.50', 'ga': 195, 'gaa': '2.58', 'saves': 1653, 'sv_pct': '0.894', 'w': 52, 'l': 24, 't': 2},
        {'name': 'Wayne Ryan', 'career': '1964-67', 'gp': 44, 'mins': '2376.60', 'ga': 100, 'gaa': '2.52', 'saves': 905, 'sv_pct': '0.900', 'w': 29, 'l': 6, 't': 1},
        {'name': 'David Crisafulli', 'career': '1965-67', 'gp': 11, 'mins': '100.00', 'ga': 2, 'gaa': '1.20', 'saves': 22, 'sv_pct': '0.917', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Jim McCann', 'career': '1966-69', 'gp': 62, 'mins': '3281.40', 'ga': 156, 'gaa': '2.85', 'saves': 1269, 'sv_pct': '0.891', 'w': 38, 'l': 17, 't': 2},
        {'name': 'Mark Fennie', 'career': '1967-69', 'gp': 18, 'mins': '670.00', 'ga': 29, 'gaa': '2.60', 'saves': 252, 'sv_pct': '0.897', 'w': 6, 'l': 2, 't': 1},
        {'name': 'Saul Weiss', 'career': '1968-70', 'gp': 1, 'mins': '2.05', 'ga': 0, 'gaa': '0.00', 'saves': 0, 'sv_pct': '0.000', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Stefen Brueckner', 'career': '1969-71', 'gp': 3, 'mins': '80.00', 'ga': 3, 'gaa': '2.25', 'saves': 13, 'sv_pct': '0.813', 'w': 1, 'l': 0, 't': 0},
        {'name': 'Dan Brady', 'career': '1969-72', 'gp': 51, 'mins': '2770.00', 'ga': 105, 'gaa': '2.27', 'saves': 991, 'sv_pct': '0.904', 'w': 41, 'l': 6, 't': 1},
        {'name': 'Tim Regan', 'career': '1969-72', 'gp': 46, 'mins': '2490.00', 'ga': 99, 'gaa': '2.39', 'saves': 985, 'sv_pct': '0.909', 'w': 32, 'l': 7, 't': 1},
        {'name': 'Ed Walsh', 'career': '1971-74', 'gp': 59, 'mins': '3318.00', 'ga': 160, 'gaa': '2.89', 'saves': 1633, 'sv_pct': '0.911', 'w': 41, 'l': 14, 't': 1},
        {'name': 'Joe Robillard', 'career': '1971-74', 'gp': 8, 'mins': '265.00', 'ga': 13, 'gaa': '2.94', 'saves': 98, 'sv_pct': '0.883', 'w': 3, 'l': 0, 't': 0},
        {'name': 'John Bresnehan', 'career': '1972-73', 'gp': 3, 'mins': '40.00', 'ga': 1, 'gaa': '1.50', 'saves': 10, 'sv_pct': '0.909', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Pat Devlin', 'career': '1973-76', 'gp': 29, 'mins': '1611.00', 'ga': 106, 'gaa': '3.95', 'saves': 692, 'sv_pct': '0.867', 'w': 21, 'l': 5, 't': 0},
        {'name': 'Brian Durocher', 'career': '1974-78', 'gp': 65, 'mins': '3698.00', 'ga': 246, 'gaa': '3.99', 'saves': 1572, 'sv_pct': '0.865', 'w': 47, 'l': 13, 't': 1},
        {'name': 'Jim Craig', 'career': '1976-79', 'gp': 65, 'mins': '3846.20', 'ga': 243, 'gaa': '3.79', 'saves': 1816, 'sv_pct': '0.882', 'w': 50, 'l': 10, 't': 3},
        {'name': 'Bob Wels', 'career': '1977-78', 'gp': 1, 'mins': '15.00', 'ga': 3, 'gaa': '12.00', 'saves': 6, 'sv_pct': '0.667', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Jeff Weisman', 'career': '1978-82', 'gp': 40, 'mins': '2337.50', 'ga': 166, 'gaa': '4.26', 'saves': 1159, 'sv_pct': '0.875', 'w': 20, 'l': 19, 't': 0},
        {'name': 'Bob Barich', 'career': '1979-83', 'gp': 40, 'mins': '2291.55', 'ga': 153, 'gaa': '4.01', 'saves': 1086, 'sv_pct': '0.877', 'w': 16, 'l': 22, 't': 0},
        {'name': 'Cleon Daskalakis', 'career': '1980-84', 'gp': 87, 'mins': '4869.63', 'ga': 257, 'gaa': '3.17', 'saves': 2440, 'sv_pct': '0.905', 'w': 53, 'l': 25, 't': 4},
        {'name': 'Bob Deraney', 'career': '1983-87', 'gp': 41, 'mins': '2316.60', 'ga': 140, 'gaa': '3.63', 'saves': 1106, 'sv_pct': '0.888', 'w': 21, 'l': 12, 't': 4},
        {'name': 'Terry Taillefer', 'career': '1983-87', 'gp': 76, 'mins': '4260.40', 'ga': 242, 'gaa': '3.41', 'saves': 2030, 'sv_pct': '0.893', 'w': 38, 'l': 23, 't': 7},
        {'name': 'Peter Fish', 'career': '1984-89', 'gp': 67, 'mins': '3823.55', 'ga': 274, 'gaa': '4.30', 'saves': 2001, 'sv_pct': '0.880', 'w': 28, 'l': 32, 't': 4},
        {'name': 'John Bradley', 'career': '1987-91', 'gp': 47, 'mins': '2659.78', 'ga': 175, 'gaa': '3.95', 'saves': 1205, 'sv_pct': '0.873', 'w': 25, 'l': 15, 't': 3},
        {'name': 'Bryan LaFort', 'career': '1988-89', 'gp': 11, 'mins': '584.40', 'ga': 48, 'gaa': '4.93', 'saves': 273, 'sv_pct': '0.850', 'w': 3, 'l': 7, 't': 0},
        {'name': 'Scott Cashman', 'career': '1989-93', 'gp': 99, 'mins': '5679.93', 'ga': 320, 'gaa': '3.38', 'saves': 2468, 'sv_pct': '0.885', 'w': 60, 'l': 31, 't': 4},
        {'name': 'Chris Bise', 'career': '1990-94', 'gp': 2, 'mins': '18.20', 'ga': 4, 'gaa': '13.19', 'saves': 6, 'sv_pct': '0.600', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Derek Herlofsky', 'career': '1991-95', 'gp': 72, 'mins': '4025.77', 'ga': 182, 'gaa': '2.71', 'saves': 1540, 'sv_pct': '0.894', 'w': 49, 'l': 14, 't': 5},
        {'name': 'J.P. McKersie', 'career': '1991-96', 'gp': 48, 'mins': '2401.17', 'ga': 123, 'gaa': '3.07', 'saves': 984, 'sv_pct': '0.889', 'w': 28, 'l': 7, 't': 3},
        {'name': 'Shawn Ferullo', 'career': '1993-97', 'gp': 9, 'mins': '62.62', 'ga': 6, 'gaa': '5.75', 'saves': 35, 'sv_pct': '0.854', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Tom Noble', 'career': '1994-98', 'gp': 79, 'mins': '4491.83', 'ga': 209, 'gaa': '2.79', 'saves': 1718, 'sv_pct': '0.892', 'w': 55, 'l': 16, 't': 5},
        {'name': 'Michel Larocque', 'career': '1995-99', 'gp': 97, 'mins': '5643.15', 'ga': 267, 'gaa': '2.84', 'saves': 2412, 'sv_pct': '0.900', 'w': 57, 'l': 27, 't': 9},
        {'name': 'Jason Tapp', 'career': '1998-02', 'gp': 50, 'mins': '2650.07', 'ga': 148, 'gaa': '3.35', 'saves': 1102, 'sv_pct': '0.882', 'w': 18, 'l': 22, 't': 4},
        {'name': 'Rick DiPietro', 'career': '1999-00', 'gp': 29, 'mins': '1791.22', 'ga': 73, 'gaa': '2.45', 'saves': 762, 'sv_pct': '0.913', 'w': 18, 'l': 5, 't': 5},
        {'name': 'Andy Warren', 'career': '1999-03', 'gp': 3, 'mins': '11.47', 'ga': 1, 'gaa': '5.23', 'saves': 6, 'sv_pct': '0.857', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Sean Fields', 'career': '2000-04', 'gp': 123, 'mins': '7308.22', 'ga': 322, 'gaa': '2.64', 'saves': 3055, 'sv_pct': '0.905', 'w': 62, 'l': 44, 't': 14},
        {'name': 'Stephen Siwiec', 'career': '2002-06', 'gp': 3, 'mins': '996.20', 'ga': 49, 'gaa': '2.95', 'saves': 398, 'sv_pct': '0.890', 'w': 8, 'l': 5, 't': 3},
        {'name': 'John Curry', 'career': '2003-07', 'gp': 107, 'mins': '6271.18', 'ga': 217, 'gaa': '2.07', 'saves': 2606, 'sv_pct': '0.923', 'w': 59, 'l': 29, 't': 15},
        {'name': 'Karson Gillespie', 'career': '2004-08', 'gp': 22, 'mins': '966.23', 'ga': 46, 'gaa': '2.86', 'saves': 369, 'sv_pct': '0.889', 'w': 6, 'l': 8, 't': 2},
        {'name': 'Brett Bennett', 'career': '2006-08', 'gp': 32, 'mins': '1840.20', 'ga': 79, 'gaa': '2.58', 'saves': 635, 'sv_pct': '0.889', 'w': 17, 'l': 10, 't': 3},
        {'name': 'Adam Kraus', 'career': '2007-11', 'gp': 5, 'mins': '145.27', 'ga': 9, 'gaa': '3.72', 'saves': 65, 'sv_pct': '0.878', 'w': 1, 'l': 1, 't': 0},
        {'name': 'Kieran Millan', 'career': '2008-12', 'gp': 138, 'mins': '8188.32', 'ga': 352, 'gaa': '2.58', 'saves': 3768, 'sv_pct': '0.915', 'w': 81, 'l': 42, 't': 12},
        {'name': 'Grant Rollheiser', 'career': '2008-12', 'gp': 31, 'mins': '1570.68', 'ga': 75, 'gaa': '2.86', 'saves': 613, 'sv_pct': '0.891', 'w': 14, 'l': 8, 't': 4},
        {'name': 'Anthony Moccia', 'career': '2011-15', 'gp': 4, 'mins': '10.35', 'ga': 1, 'gaa': '5.80', 'saves': 3, 'sv_pct': '0.750', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Matt O\'Connor', 'career': '2012-15', 'gp': 76, 'mins': '4422.70', 'ga': 188, 'gaa': '2.55', 'saves': 2181, 'sv_pct': '0.921', 'w': 40, 'l': 21, 't': 10},
        {'name': 'Sean Maguire', 'career': '2012-16', 'gp': 62, 'mins': '3469.87', 'ga': 149, 'gaa': '2.58', 'saves': 1761, 'sv_pct': '0.922', 'w': 29, 'l': 29, 't': 1},
        {'name': 'Connor LaCouvee', 'career': '2014-17', 'gp': 32, 'mins': '1648.30', 'ga': 77, 'gaa': '2.80', 'saves': 737, 'sv_pct': '0.905', 'w': 14, 'l': 9, 't': 5},
        {'name': 'Max Prawdzik', 'career': '2016-19', 'gp': 6, 'mins': '171.55', 'ga': 7, 'gaa': '2.45', 'saves': 69, 'sv_pct': '0.908', 'w': 1, 'l': 1, 't': 0},
        {'name': 'Jake Oettinger', 'career': '2016-19', 'gp': 109, 'mins': '6566.63', 'ga': 256, 'gaa': '2.34', 'saves': 3054, 'sv_pct': '0.923', 'w': 58, 'l': 40, 't': 11},
        {'name': 'Nico Lynch', 'career': '2017-20', 'gp': 1, 'mins': '7.20', 'ga': 1, 'gaa': '8.33', 'saves': 4, 'sv_pct': '0.800', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Vinnie Purpura', 'career': '2018-20', 'gp': 6, 'mins': '225.45', 'ga': 14, 'gaa': '3.73', 'saves': 119, 'sv_pct': '0.895', 'w': 0, 'l': 4, 't': 0},
        {'name': 'Sam Tucker', 'career': '2019-20', 'gp': 26, 'mins': '1484.37', 'ga': 62, 'gaa': '2.51', 'saves': 723, 'sv_pct': '0.914', 'w': 10, 'l': 8, 't': 6},
        {'name': 'Ashton Abel', 'career': '2019-22', 'gp': 15, 'mins': '572.05', 'ga': 31, 'gaa': '3.25', 'saves': 251, 'sv_pct': '0.890', 'w': 3, 'l': 4, 't': 2},
        {'name': 'Vinny Duplessis', 'career': '2020-23', 'gp': 40, 'mins': '1174.38', 'ga': 43, 'gaa': '2.20', 'saves': 460, 'sv_pct': '0.915', 'w': 14, 'l': 6, 't': 0},
        {'name': 'Drew Commesso', 'career': '2020-23', 'gp': 74, 'mins': '4161.13', 'ga': 178, 'gaa': '2.57', 'saves': 1884, 'sv_pct': '0.914', 'w': 43, 'l': 22, 't': 4},
        {'name': 'Patrick Schena', 'career': '2022-23', 'gp': 1, 'mins': '0.15', 'ga': 0, 'gaa': '0.00', 'saves': 0, 'sv_pct': '0.000', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Henry Graham', 'career': '2023-24', 'gp': 2, 'mins': '5.27', 'ga': 0, 'gaa': '0.00', 'saves': 2, 'sv_pct': '1.000', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Nick Howard', 'career': '2023-24', 'gp': 1, 'mins': '0.10', 'ga': 0, 'gaa': '0.00', 'saves': 0, 'sv_pct': '-', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Mathieu Caron', 'career': '2023-25', 'gp': 61, 'mins': '5944.33', 'ga': 154, 'gaa': '1.55', 'saves': 1549, 'sv_pct': '0.910', 'w': 40, 'l': 16, 't': 3},
        {'name': 'Max Lacroix', 'career': '2023-25', 'gp': 8, 'mins': '222.70', 'ga': 12, 'gaa': '3.23', 'saves': 88, 'sv_pct': '0.880', 'w': 1, 'l': 2, 't': 0},
        {'name': 'Billy Girard IV', 'career': '2024-25', 'gp': 4, 'mins': '5.25', 'ga': 1, 'gaa': '11.43', 'saves': 4, 'sv_pct': '0.800', 'w': 0, 'l': 0, 't': 0},
        {'name': 'Mikhail Yegorov', 'career': '2024-25', 'gp': 18, 'mins': '1058.90', 'ga': 38, 'gaa': '2.15', 'saves': 486, 'sv_pct': '0.927', 'w': 11, 'l': 6, 't': 1},
    ]
    return goalies

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False) 