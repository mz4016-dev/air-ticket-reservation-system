import os
from datetime import datetime
from flask import Flask, render_template, request, session, redirect, url_for
import pymysql.cursors

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'dev_secret_key_change_in_prod')

conn = pymysql.connect(
    host=os.environ.get('DB_HOST', 'localhost'),
    user=os.environ.get('DB_USER', 'root'),
    password=os.environ.get('DB_PASSWORD', ''),
    db=os.environ.get('DB_NAME', 'AirTicketReservation'),
    charset='utf8mb4',
    cursorclass=pymysql.cursors.DictCursor,
    autocommit=True
)

def get_cursor():
    conn.ping(reconnect=True)
    return conn.cursor()

# index
@app.route('/')
def home():
    return render_template('index.html')

# search flight
@app.route('/search_flights', methods=['GET'])
def search_flights():
    source = request.args.get('source')
    destination = request.args.get('destination')
    departure_date = request.args.get('departure_date')

    cursor = get_cursor()
    query = (
        " SELECT f.* "
        " FROM flight f "
        " JOIN airport dep ON f.departure_airport = dep.airport_name "
        " JOIN airport arr ON f.arrival_airport = arr.airport_name "
        " WHERE (f.departure_airport = %s OR dep.airport_city = %s) "
            " AND (f.arrival_airport = %s OR arr.airport_city = %s) "
            " AND DATE(f.departure_time) = %s "
            " AND f.status = 'upcoming'"
    )
    cursor.execute(query, (source, source, destination, destination, departure_date))
    flights = cursor.fetchall()
    cursor.close()

    return render_template('index.html', flights=flights, searched=True)

# flight status
@app.route('/flight_status', methods=['GET'])
def flight_status():
    airline_name = request.args.get('airline_name')
    flight_num = request.args.get('flight_num')
    flight_date = request.args.get('flight_date')

    cursor = get_cursor()
    query = (
    " SELECT * "
    " FROM flight "
    " WHERE airline_name = %s "
        " AND flight_num = %s "
        " AND (DATE(departure_time) = %s OR DATE(arrival_time) = %s) "
    )
    cursor.execute(query, (airline_name, flight_num, flight_date, flight_date))
    flights = cursor.fetchall()
    cursor.close()

    return render_template('index.html', flights=flights, searched=True)

# login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    
    role = request.form.get('role')
    username = request.form.get('username')
    password = request.form.get('password')

    cursor = get_cursor()
    if role =='customer':
        query = ("SELECT * FROM customer WHERE email = %s AND password = MD5(%s)")
        cursor.execute(query, (username, password))
    elif role =='booking_agent':
        query = ("SELECT * FROM booking_agent WHERE email = %s AND password = MD5(%s)")
        cursor.execute(query, (username, password))
    elif role =='airline_staff': 
        query = ("SELECT * FROM airline_staff WHERE username = %s AND password = MD5(%s)") 
        cursor.execute(query, (username, password))
    else:
        cursor.close()
        return render_template('login.html', error= 'Invalid role selected.')
    
    user = cursor.fetchone()
    cursor.close()

    if user:
        session['username'] = username
        session['role'] = role
        if role =='customer':
            return redirect(url_for('customer_home'))
        elif role =='booking_agent':
            session['booking_agent_id'] = user['booking_agent_id']
            return redirect(url_for('agent_home'))
        elif role =='airline_staff':
            session['airline_name'] = user['airline_name']
            return redirect(url_for('staff_home'))
        
    return render_template('login.html', error='Invalid username or password.')

# logout
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# customer home
@app.route('/customer_home')
def customer_home():
    email = session.get('username')
    if session.get('role') != 'customer':
        return redirect(url_for('login'))
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    source = request.args.get('source')
    destination = request.args.get('destination')
    spend_start = request.args.get('spend_start')
    spend_end = request.args.get('spend_end')
    error = request.args.get('error')

    params = [email]
    cursor = get_cursor()
    query = (
        " SELECT * FROM purchases p  "
        " JOIN ticket t ON p.ticket_id = t.ticket_id "
        " JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
        " JOIN airport dep ON f.departure_airport = dep.airport_name "
        " JOIN airport arr ON f.arrival_airport = arr.airport_name "
        " WHERE p.customer_email = %s "
    )
    if not (start_date or end_date or source or destination):
        query += (" AND f.status = 'upcoming' ") 
    if start_date:
        query += (" AND DATE(f.departure_time) >= %s ")
        params.append(start_date)
    if end_date:
        query += (" AND DATE (f.departure_time) <= %s")
        params.append(end_date)
    if source:
        query += (" AND (f.departure_airport = %s OR dep.airport_city = %s)")
        params.extend([source, source])
    if destination:
        query += (" AND (f.arrival_airport = %s OR arr.airport_city = %s)")
        params.extend([destination, destination])
    cursor.execute(query, tuple(params)) 
    flights = cursor.fetchall()   

    if spend_start and spend_end:
        query = (
            "SELECT SUM(f.price) AS total_spent FROM purchases p "
            "JOIN ticket t ON p.ticket_id = t.ticket_id "
            "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num " 
            "WHERE p.customer_email = %s AND p.purchase_date BETWEEN %s AND %s "
            )
        cursor.execute(query, (email, spend_start, spend_end))
        total_spent = cursor.fetchone()['total_spent'] or 0

        query = ( 
            "SELECT DATE_FORMAT(p.purchase_date, '%%Y-%%m') AS month, " 
            "SUM(f.price) AS monthly_spent FROM purchases p "
            "JOIN ticket t ON p.ticket_id = t.ticket_id "
            "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num " 
            "WHERE p.customer_email = %s AND p.purchase_date BETWEEN %s AND %s "
            "GROUP BY month ORDER BY month"
            )
        cursor.execute(query, (email, spend_start, spend_end))
        monthly_spending = cursor.fetchall()

    else:
        query = (
            "SELECT SUM(f.price) AS total_spent FROM purchases p "
            "JOIN ticket t ON p.ticket_id = t.ticket_id "
            "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num " 
            "WHERE p.customer_email = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)" # find all spending within the year
        )        
        cursor.execute(query, (email,))
        total_spent = cursor.fetchone()['total_spent'] or 0

        query = (
            "SELECT DATE_FORMAT(p.purchase_date, '%%Y-%%m') AS month, SUM(f.price) AS monthly_spent FROM purchases p " 
            "JOIN ticket t ON p.ticket_id = t.ticket_id "
            "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num " 
            "WHERE p.customer_email = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH) " # find all spending within the last six months
            "GROUP BY month ORDER BY month "
        )
        cursor.execute(query, (email,))
        monthly_spending = cursor.fetchall()
        
    cursor.close()
    return render_template('customer_home.html', username=email, flights=flights, total_spent = total_spent, monthly_spending = monthly_spending, error = error)

#Purchase Tickets
@app.route('/purchase_ticket', methods=['POST'])
def purchase_ticket():
    role = session.get('role')
    if role not in ('customer', 'booking_agent'):
        return redirect(url_for('login'))

    if role == 'customer':
        customer_email = session['username']
        agent_id = None
        home_endpoint = 'customer_home'
    else:
        agent_email = session['username']
        agent_id = session['booking_agent_id']
        customer_email = request.form.get('customer_email')
        home_endpoint = 'agent_home'

    airline_name = request.form['airline_name']
    flight_number = request.form['flight_num']

    cursor = get_cursor()

    # who brought the flight/ flight open/ seats available

    if role == 'booking_agent':
        cursor.execute(
            "SELECT * FROM booking_agent_work_for WHERE email = %s AND airline_name = %s",
            (agent_email, airline_name)
        )
        if not cursor.fetchone():
            cursor.close()
            return redirect(url_for(home_endpoint, error='You are not authorized to sell tickets for this airline.'))

        cursor.execute("SELECT * FROM customer WHERE email = %s", (customer_email,))
        if not cursor.fetchone():
            cursor.close()
            return redirect(url_for(home_endpoint, error='Customer email does not exist.'))
    
    # Get the flight's status and the assigned airplane's seat capacity
    cursor.execute(
        "SELECT f.status, a.seats FROM flight f "
        "JOIN airplane a ON f.airline_name = a.airline_name AND f.airplane_id = a.airplane_id "
        "WHERE f.airline_name = %s AND f.flight_num = %s",
        (airline_name, flight_number)
    )
    flight_info = cursor.fetchone()

    if not flight_info or flight_info['status'] != 'upcoming':
        cursor.close()
        return redirect(url_for(home_endpoint, error='Tickets can only be purchased for upcoming flights.'))
    
    #Count how many tickets have already been sold for this flight
    cursor.execute(
        "SELECT COUNT(*) AS sold FROM ticket WHERE airline_name = %s AND flight_num = %s",
        (airline_name, flight_number)
    )
    sold_info = cursor.fetchone()

    if sold_info['sold'] >= flight_info['seats']:
        cursor.close()
        return redirect(url_for(home_endpoint, error='Sorry, this flight is sold out.'))

    cursor.execute("SELECT MAX(ticket_id) AS max_id FROM ticket")
    result = cursor.fetchone()
    next_id = (result['max_id'] or 0) + 1

    cursor.execute(
        "INSERT INTO ticket (ticket_id, airline_name, flight_num) VALUES (%s, %s, %s)",
        (next_id, airline_name, flight_number)
    )
    cursor.execute(
        "INSERT INTO purchases (ticket_id, customer_email, booking_agent_id, purchase_date) "
        "VALUES (%s, %s, %s, CURDATE())",
        (next_id, customer_email, agent_id)
    )

    conn.commit()
    cursor.close()
    return redirect(url_for(home_endpoint))

#agent home 
@app.route('/agent_home')
def agent_home():
    if session.get('role') != 'booking_agent':
        return redirect(url_for('login'))
    
    email = session.get('username')
    agent_id = session.get('booking_agent_id')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    source = request.args.get('source')
    destination = request.args.get('destination')
    comm_start = request.args.get('comm_start')
    comm_end = request.args.get('comm_end')
    error = request.args.get('error')

    cursor= conn.cursor()

    query = (
        " SELECT * FROM purchases p  "
        " JOIN ticket t ON p.ticket_id = t.ticket_id "
        " JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
        " JOIN airport dep ON f.departure_airport = dep.airport_name "
        " JOIN airport arr ON f.arrival_airport = arr.airport_name "
        " WHERE p.booking_agent_id = %s "
    )
    params = [agent_id]
    if not (start_date or end_date or source or destination):
        query += (" AND f.status = 'upcoming' ") 
    if start_date:
        query += (" AND DATE(f.departure_time) >= %s ")
        params.append(start_date)
    if end_date:
        query += (" AND DATE (f.departure_time) <= %s")
        params.append(end_date)
    if source:
        query += (" AND (f.departure_airport = %s OR dep.airport_city = %s)")
        params.extend([source, source])
    if destination:
        query += (" AND (f.arrival_airport = %s OR arr.airport_city = %s)")
        params.extend([destination, destination])
    cursor.execute(query, tuple(params))    
    flights = cursor.fetchall()


    if comm_start and comm_end: 
        query = ("SELECT SUM(f.price * 0.10) AS total_commission, AVG(f.price * 0.10) AS avg_commission, "
        " COUNT(p.ticket_id) AS total_tickets FROM purchases p  "
        " JOIN ticket t ON p.ticket_id = t.ticket_id "
        " JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
        " JOIN airport dep ON f.departure_airport = dep.airport_name "
        " JOIN airport arr ON f.arrival_airport = arr.airport_name "
        " WHERE p.booking_agent_id = %s AND p.purchase_date BETWEEN %s AND %s " 
        )
        cursor.execute(query, (agent_id, comm_start, comm_end))
    else: 
        query = ("SELECT SUM(f.price * 0.10) AS total_commission, AVG(f.price * 0.10) AS avg_commission, "
        " COUNT(p.ticket_id) AS total_tickets FROM purchases p  "
        " JOIN ticket t ON p.ticket_id = t.ticket_id "
        " JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
        " JOIN airport dep ON f.departure_airport = dep.airport_name "
        " JOIN airport arr ON f.arrival_airport = arr.airport_name "
        " WHERE p.booking_agent_id = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY) " 
        )
        cursor.execute(query, (agent_id, ))

    comm_row = cursor.fetchone()
    total_commission = round(float(comm_row['total_commission'] or 0), 2)
    avg_commission = round(float(comm_row['avg_commission'] or 0), 2)
    total_tickets = comm_row['total_tickets'] or 0

    query = ("SELECT p.customer_email, COUNT(p.ticket_id) AS ticket_count "
            "FROM purchases p WHERE p.booking_agent_id = %s AND p.purchase_date "
            ">= DATE_SUB(CURDATE(), INTERVAL 6 MONTH) "
            "GROUP BY p.customer_email ORDER BY ticket_count DESC LIMIT 5 ")
    cursor.execute(query, (agent_id, ))
    top_customers_tickets = cursor.fetchall()

    query = ("SELECT p.customer_email, ROUND(SUM(f.price * 0.10), 2) AS total_comm FROM purchases p "
            "JOIN ticket t ON p.ticket_id = t.ticket_id "
            "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
            "WHERE p.booking_agent_id = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)" 
            "GROUP BY p.customer_email ORDER BY total_comm DESC LIMIT 5"  
            )
    cursor.execute(query, (agent_id, ))
    top_customers_commission = cursor.fetchall()
    cursor.close()
    return render_template('agent_home.html', username = email, flights = flights, total_commission=total_commission, 
                        avg_commission = avg_commission, total_tickets = total_tickets, top_customers_tickets = top_customers_tickets,
                        top_customers_commission = top_customers_commission, error = error )

# staff home
def get_staff_permissions(username):
    cursor = get_cursor()
    query = ("SELECT permission_type FROM permission WHERE username = %s")
    cursor.execute(query, (username,))
    rows = cursor.fetchall()
    cursor.close()
    return [row['permission_type'] for row in rows]

@app.route('/staff_home')
def staff_home():
    if session.get('role') != 'airline_staff':
        return redirect(url_for('login'))
    
    username = session.get('username')
    airline_name = session.get('airline_name')

    permissions = get_staff_permissions(username)

    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    source = request.args.get('source')
    destination = request.args.get('destination')
    flight_num = request.args.get('flight_num')
    customer_email = request.args.get('customer_email')
    report_start = request.args.get('report_start')
    report_end = request.args.get('report_end')
    error = request.args.get('error')
    message = request.args.get('message')

    cursor =conn.cursor()
    query = (
        " SELECT f.* FROM flight f  "
        " JOIN airport dep ON f.departure_airport = dep.airport_name "
        " JOIN airport arr ON f.arrival_airport = arr.airport_name "
        " WHERE f.airline_name = %s "
    )

    params = [airline_name]
    if not (start_date or end_date or source or destination):
        query += ("AND f.departure_time BETWEEN NOW() AND DATE_ADD(NOW(), INTERVAL 30 DAY) ")
    if start_date:
        query += (" AND DATE(f.departure_time) >= %s ")
        params.append(start_date)
    if end_date:
        query += (" AND DATE (f.departure_time) <= %s")
        params.append(end_date)
    if source:
        query += (" AND (f.departure_airport = %s OR dep.airport_city = %s)")
        params.extend([source, source])
    if destination:
        query += (" AND (f.arrival_airport = %s OR arr.airport_city = %s)")
        params.extend([destination, destination])
    cursor.execute(query, tuple(params))    
    flights = cursor.fetchall()

    flight_customers = []
    if flight_num:
        query = ("SELECT DISTINCT c.email, c.name, c.phone_number, c.passport_number "
                "FROM purchases p JOIN ticket t ON p.ticket_id = t.ticket_id "
                " JOIN customer c ON p.customer_email = c.email "
                " WHERE t.airline_name = %s AND t.flight_num = %s ")
        cursor.execute(query, (airline_name, flight_num) )
        flight_customers = cursor.fetchall()
    
    query = ("SELECT ba.email, p.booking_agent_id, COUNT(p.ticket_id) AS tickets_sold "
            "FROM purchases p JOIN ticket t ON p.ticket_id = t.ticket_id " 
            "JOIN booking_agent ba ON p.booking_agent_id = ba.booking_agent_id "
            "WHERE t.airline_name = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH) "
            "GROUP BY ba.email, p.booking_agent_id ORDER BY tickets_sold "
            "DESC LIMIT 5 ")
    cursor.execute(query, (airline_name,))
    top_agents_month = cursor.fetchall()
    
    query = ("SELECT ba.email, p.booking_agent_id, COUNT(p.ticket_id) AS tickets_sold "
            "FROM purchases p JOIN ticket t ON p.ticket_id = t.ticket_id " 
            "JOIN booking_agent ba ON p.booking_agent_id = ba.booking_agent_id "
            "WHERE t.airline_name = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) "
            "GROUP BY ba.email, p.booking_agent_id ORDER BY tickets_sold "
            "DESC LIMIT 5 ")
    cursor.execute(query, (airline_name,))
    top_agents_year = cursor.fetchall()
    
    query = ("SELECT ba.email, p.booking_agent_id, ROUND(SUM(f.price * 0.10), 2) AS total_commission " 
            "FROM purchases p JOIN ticket t ON p.ticket_id = t.ticket_id " 
            "JOIN booking_agent ba ON p.booking_agent_id = ba.booking_agent_id "
            "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
            "WHERE t.airline_name = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) "
            "GROUP BY ba.email, p.booking_agent_id ORDER BY total_commission "
            "DESC LIMIT 5 ")
    cursor.execute(query, (airline_name,))
    top_agents_commission = cursor.fetchall()
    
    query = ("SELECT c.email, c.name, COUNT(p.ticket_id) AS trip_count "
            "FROM purchases p JOIN ticket t ON p.ticket_id = t.ticket_id " 
            "JOIN customer c ON p.customer_email = c.email "
            "WHERE t.airline_name = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) "
            "GROUP BY c.email, c.name ORDER BY trip_count DESC LIMIT 1 ")
    cursor.execute(query, (airline_name,))
    most_frequent_customer = cursor.fetchone()

    customer_flights=[]
    if customer_email:
        query =( "SELECT f.* "
                "FROM purchases p JOIN ticket t ON p.ticket_id = t.ticket_id " 
                "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
                "WHERE t.airline_name = %s AND p.customer_email = %s ")
        cursor.execute(query, (airline_name, customer_email))
        customer_flights = cursor.fetchall()

    if report_start and report_end:
        query = ("SELECT DATE_FORMAT(p.purchase_date, '%%Y-%%m') AS month, COUNT(p.ticket_id) AS tickets_sold "
                "FROM purchases p JOIN ticket t ON p.ticket_id = t.ticket_id WHERE t.airline_name = %s "
                "AND p.purchase_date BETWEEN %s AND %s GROUP BY month ORDER BY month "
                )
        cursor.execute(query, (airline_name, report_start, report_end))
    else:
        query = ("SELECT DATE_FORMAT(p.purchase_date, '%%Y-%%m') AS month, COUNT(p.ticket_id) AS tickets_sold "
                "FROM purchases p JOIN ticket t ON p.ticket_id = t.ticket_id WHERE t.airline_name = %s "
                "AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) GROUP BY month ORDER BY month "
                )
        cursor.execute(query, (airline_name,))

    monthly_tickets = cursor.fetchall()
    total_tickets_period = sum(row['tickets_sold'] for row in monthly_tickets)

    # direct month
    query = ("SELECT SUM(f.price) AS direct_rev FROM purchases p "
            "JOIN ticket t ON p.ticket_id = t.ticket_id "
            "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
            "WHERE t.airline_name = %s AND p.booking_agent_id IS NULL AND p.purchase_date >= DATE_SUB(CURDATE(),"
            "INTERVAL 1 MONTH)")
    cursor.execute(query, (airline_name,))
    direct_month = cursor.fetchone()['direct_rev'] or 0
    
    # indirect month
    query = ("SELECT SUM(f.price) AS indirect_rev FROM purchases p "
            "JOIN ticket t ON p.ticket_id = t.ticket_id "
            "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
            "WHERE t.airline_name = %s AND p.booking_agent_id IS NOT NULL AND p.purchase_date >= DATE_SUB(CURDATE(),"
            "INTERVAL 1 MONTH)")
    cursor.execute(query, (airline_name,))
    indirect_month = cursor.fetchone()['indirect_rev'] or 0

    # direct year
    query = ("SELECT SUM(f.price) AS direct_rev FROM purchases p "
    "JOIN ticket t ON p.ticket_id = t.ticket_id "
    "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
    "WHERE t.airline_name = %s AND p.booking_agent_id IS NULL AND p.purchase_date >= DATE_SUB(CURDATE(),"
    "INTERVAL 1 YEAR)")
    cursor.execute(query, (airline_name,))
    direct_year = cursor.fetchone()['direct_rev'] or 0

    # indirect year
    query = ("SELECT SUM(f.price) AS indirect_rev FROM purchases p "
    "JOIN ticket t ON p.ticket_id = t.ticket_id "
    "JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
    "WHERE t.airline_name = %s AND p.booking_agent_id IS NOT NULL AND p.purchase_date >= DATE_SUB(CURDATE(),"
    "INTERVAL 1 YEAR)")
    cursor.execute(query, (airline_name,))
    indirect_year = cursor.fetchone()['indirect_rev'] or 0

    query = ("SELECT arr.airport_City, COUNT(p.ticket_id) AS visits FROM purchases p "
             "JOIN ticket t ON p.ticket_id = t.ticket_id JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
             "JOIN airport arr ON f.arrival_airport = arr.airport_name "
             "WHERE t.airline_name = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 3 MONTH) "
             "GROUP BY arr.airport_city ORDER BY visits DESC LIMIT 3 ")
    cursor.execute(query, (airline_name,))
    top_dest_3m = cursor.fetchall()

    query = ("SELECT arr.airport_City, COUNT(p.ticket_id) AS visits FROM purchases p "
             "JOIN ticket t ON p.ticket_id = t.ticket_id JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num "
             "JOIN airport arr ON f.arrival_airport = arr.airport_name "
             "WHERE t.airline_name = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) "
             "GROUP BY arr.airport_city ORDER BY visits DESC LIMIT 3")
    cursor.execute(query, (airline_name,))
    top_dest_1y = cursor.fetchall()

    query = ("SELECT * FROM airplane WHERE airline_name = %s")
    cursor.execute(query, (airline_name,))
    airplanes = cursor.fetchall()
    cursor.close()
    return render_template('staff_home.html', username=username, airline_name=airline_name, permissions=permissions, 
                           flights=flights, flight_num=flight_num, flight_customers=flight_customers, top_agents_month=top_agents_month, 
                           top_agents_year=top_agents_year, top_agents_commission=top_agents_commission, most_frequent_customer=most_frequent_customer, 
                           customer_email=customer_email, customer_flights=customer_flights, monthly_tickets=monthly_tickets,
                           total_tickets_period=total_tickets_period, direct_month=direct_month, indirect_month=indirect_month, 
                           direct_year=direct_year, indirect_year=indirect_year, top_dest_3m=top_dest_3m, top_dest_1y=top_dest_1y,
                           airplanes=airplanes, error=error, message=message )

# change flight status (Operator)
@app.route('/change_flight_status', methods=['POST'])
def change_flight_status():
    if session.get('role') != 'airline_staff':
        return redirect(url_for('login'))
    if 'Operator' not in get_staff_permissions(session.get('username')):
        return redirect(url_for('staff_home', error='Operator permission required to change flight status.'))

    airline_name = session.get('airline_name')
    flight_num = request.form.get('flight_num')
    status = request.form.get('status')

    cursor = get_cursor()
    cursor.execute("SELECT * FROM flight WHERE airline_name = %s AND flight_num = %s", (airline_name, flight_num))
    if not cursor.fetchone():
        cursor.close()
        return redirect(url_for('staff_home', error='Flight not found for your airline.'))

    cursor.execute("UPDATE flight SET status = %s WHERE airline_name = %s AND flight_num = %s", (status, airline_name, flight_num))
    conn.commit()
    cursor.close()
    return redirect(url_for('staff_home', message='Flight status updated.'))

# create new flight (Admin)
@app.route('/create_flight', methods=['POST'])
def create_flight():
    if session.get('role') != 'airline_staff':
        return redirect(url_for('login'))
    if 'Admin' not in get_staff_permissions(session.get('username')):
        return redirect(url_for('staff_home', error='Admin permission required to create flights.'))

    airline_name = session.get('airline_name')
    flight_num = request.form.get('flight_num')
    departure_airport = request.form.get('departure_airport')
    departure_time = request.form.get('departure_time')
    arrival_airport = request.form.get('arrival_airport')
    arrival_time = request.form.get('arrival_time')
    price = request.form.get('price')
    status = request.form.get('status')
    airplane_id = request.form.get('airplane_id')

    cursor = get_cursor()
    cursor.execute("SELECT * FROM flight WHERE airline_name = %s AND flight_num = %s", (airline_name, flight_num))
    if cursor.fetchone():
        cursor.close()
        return redirect(url_for('staff_home', error='Flight number already exists for your airline.'))

    cursor.execute("SELECT * FROM airplane WHERE airline_name = %s AND airplane_id = %s", (airline_name, airplane_id))
    if not cursor.fetchone():
        cursor.close()
        return redirect(url_for('staff_home', error='Airplane ID does not belong to your airline.'))

    cursor.execute("SELECT * FROM airport WHERE airport_name = %s", (departure_airport,))
    dep_ok = cursor.fetchone() # check whether departure airport exists
    cursor.execute("SELECT * FROM airport WHERE airport_name = %s", (arrival_airport,))
    arr_ok = cursor.fetchone()
    if not dep_ok or not arr_ok: 
        cursor.close()
        return redirect(url_for('staff_home', error='Departure or arrival airport does not exist.'))

    try:
        dep_dt = datetime.fromisoformat(departure_time)
        arr_dt = datetime.fromisoformat(arrival_time)
    except (TypeError, ValueError):
        cursor.close()
        return redirect(url_for('staff_home', error='Invalid departure or arrival date/time format.'))

    if arr_dt <= dep_dt:
        cursor.close()
        return redirect(url_for('staff_home', error='Arrival time must be after departure time.'))

    query = (
        "INSERT INTO flight (airline_name, flight_num, departure_airport, departure_time, "
        "arrival_airport, arrival_time, price, status, airplane_id) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
    )
    cursor.execute(query, (airline_name, flight_num, departure_airport, departure_time, arrival_airport, arrival_time, price, status, airplane_id))
    conn.commit()
    cursor.close()
    return redirect(url_for('staff_home', message='New flight created.'))

# Add airplane (Admin)
@app.route('/add_airplane', methods=['POST'])
def add_airplane():
    if session.get('role') != 'airline_staff':
        return redirect(url_for('login'))
    if 'Admin' not in get_staff_permissions(session.get('username')):
        return redirect(url_for('staff_home', error='Admin permission required to add airplanes.'))

    airline_name = session.get('airline_name')
    airplane_id = request.form.get('airplane_id')
    seats = request.form.get('seats')

    cursor = get_cursor()
    cursor.execute("SELECT * FROM airplane WHERE airline_name = %s AND airplane_id = %s", (airline_name, airplane_id))
    if cursor.fetchone():
        cursor.close()
        return redirect(url_for('staff_home', error='Airplane ID already exists for your airline.'))

    cursor.execute("INSERT INTO airplane (airline_name, airplane_id, seats) VALUES (%s, %s, %s)", (airline_name, airplane_id, seats))
    conn.commit()
    cursor.close()
    return redirect(url_for('staff_home', message='New airplane added.'))

# Add airport (Admin)
@app.route('/add_airport', methods=['POST'])
def add_airport():
    if session.get('role') != 'airline_staff':
        return redirect(url_for('login'))
    if 'Admin' not in get_staff_permissions(session.get('username')):
        return redirect(url_for('staff_home', error='Admin permission required to add airports.'))

    airport_name = request.form.get('airport_name')
    airport_city = request.form.get('airport_city')

    cursor = get_cursor()
    cursor.execute("SELECT * FROM airport WHERE airport_name = %s", (airport_name,))
    if cursor.fetchone():
        cursor.close()
        return redirect(url_for('staff_home', error='Airport already exists.'))

    cursor.execute("INSERT INTO airport (airport_name, airport_city) VALUES (%s, %s)", (airport_name, airport_city))
    conn.commit()
    cursor.close()
    return redirect(url_for('staff_home', message='New airport added.'))

#Grant permission (Admin)
@app.route('/grant_permission', methods=['POST'])
def grant_permission():
    if session.get('role') != 'airline_staff':
        return redirect(url_for('login'))
    if 'Admin' not in get_staff_permissions(session.get('username')):
        return redirect(url_for('staff_home', error='Admin permission required to grant permissions.'))

    airline_name = session.get('airline_name')
    staff_username = request.form.get('staff_username')
    permission_type = request.form.get('permission_type')

    cursor = get_cursor()
    cursor.execute("SELECT * FROM airline_staff WHERE username = %s AND airline_name = %s", (staff_username, airline_name))
    if not cursor.fetchone():
        cursor.close()
        return redirect(url_for('staff_home', error='Staff member not found in your airline.'))

    cursor.execute("SELECT * FROM permission WHERE username = %s AND permission_type = %s", (staff_username, permission_type))
    if cursor.fetchone():
        cursor.close()
        return redirect(url_for('staff_home', error='Staff member already has this permission.'))

    cursor.execute("INSERT INTO permission (username, permission_type) VALUES (%s, %s)", (staff_username, permission_type))
    conn.commit()
    cursor.close()
    return redirect(url_for('staff_home', message='Permission granted.'))

# Add booking agent (Admin)
@app.route('/add_booking_agent', methods=['POST'])
def add_booking_agent():
    if session.get('role') != 'airline_staff':
        return redirect(url_for('login'))
    if 'Admin' not in get_staff_permissions(session.get('username')):
        return redirect(url_for('staff_home', error='Admin permission required to add booking agents.'))

    airline_name = session.get('airline_name')
    agent_email = request.form.get('agent_email')

    cursor = get_cursor()
    cursor.execute("SELECT * FROM booking_agent WHERE email = %s", (agent_email,))
    if not cursor.fetchone():
        cursor.close()
        return redirect(url_for('staff_home', error='Booking agent email does not exist.'))

    cursor.execute("SELECT * FROM booking_agent_work_for WHERE email = %s AND airline_name = %s", (agent_email, airline_name))
    if cursor.fetchone():
        cursor.close()
        return redirect(url_for('staff_home', error='Booking agent already works for your airline.'))

    cursor.execute("INSERT INTO booking_agent_work_for (email, airline_name) VALUES (%s, %s)", (agent_email, airline_name))
    conn.commit()
    cursor.close()
    return redirect(url_for('staff_home', message='Booking agent added to airline.'))

# register
@app.route('/register')
def register():
    return render_template('register.html')

# register customer
@app.route('/register_customer', methods=['POST'])
def register_customer():
    name = request.form.get('name')
    email = request.form.get('email')
    password = request.form.get('password')
    building_number = request.form.get('building_number')
    street = request.form.get('street')
    city = request.form.get('city')
    state = request.form.get('state')
    phone_number = request.form.get('phone_number')
    passport_number = request.form.get('passport_number')
    passport_expiration = request.form.get('passport_expiration')
    passport_country = request.form.get('passport_country')
    date_of_birth = request.form.get('date_of_birth')

    cursor = get_cursor()

    query = "SELECT * FROM customer WHERE email = %s"
    cursor.execute(query, (email,))
    existing_user = cursor.fetchone()
    if existing_user:
        cursor.close()
        return render_template('register.html', error = 'Email already registered.')
    else:
        query = (
            "INSERT INTO customer (email, name, password, building_number, street, city, state, "
            " phone_number, passport_number, passport_expiration, passport_country, date_of_birth) "
            " VALUES (%s, %s, MD5(%s), %s, %s, %s, %s, %s, %s, %s, %s, %s)"
        ) 
        cursor.execute(query, (email, name, password, building_number, street, city, state, phone_number, passport_number, passport_expiration, passport_country, date_of_birth))
        conn.commit()
        cursor.close()
        return redirect(url_for('login'))
    
#register agent
@app.route('/register_agent', methods=['POST'])
def register_agent():
    email = request.form.get('email')
    password = request.form.get('password')
    booking_agent_id = request.form.get('booking_agent_id')

    cursor = get_cursor()
    query =("SELECT * FROM booking_agent WHERE email = %s")
    cursor.execute(query, (email,))
    existing_agent = cursor.fetchone()

    query = ("SELECT * FROM booking_agent WHERE booking_agent_id = %s")
    cursor.execute(query, (booking_agent_id,))
    existing_id = cursor.fetchone()

    if existing_agent:
        cursor.close()
        return render_template ('register.html', error='Email already registered.')
    elif existing_id:
        cursor.close()
        return render_template ('register.html', error='Booking Agent ID already registered.')
    else:
        query = ("INSERT INTO booking_agent(email,password,booking_agent_id) VALUES(%s, MD5(%s),%s)") 
        cursor.execute(query, (email, password, booking_agent_id))
        conn.commit()
        cursor.close()
        return redirect(url_for('login'))
    
# register staff
@app.route('/register_staff', methods=['POST'])
def register_staff():
    username = request.form.get('username')
    password = request.form.get('password')
    first_name = request.form.get('first_name')
    last_name = request.form.get('last_name')
    date_of_birth = request.form.get('date_of_birth')
    airline_name = request.form.get('airline_name')

    cursor = get_cursor()
    query = ("SELECT * FROM airline_staff WHERE username = %s")
    cursor.execute(query, (username,))
    existing_staff= cursor.fetchone()

    query = (" SELECT * FROM airline WHERE airline_name = %s")
    cursor.execute(query, (airline_name,))
    valid_airline = cursor.fetchone()

    if existing_staff:
        cursor.close()
        return render_template ('register.html', error='Username already registered.')
    elif not valid_airline:
        cursor.close()
        return render_template ('register.html', error='Airline does not exist.')
    else:
        query = (" INSERT INTO airline_staff (username, password, first_name, last_name, date_of_birth, airline_name) VALUES (%s, MD5(%s), %s, %s, %s, %s)")
        cursor.execute(query, (username, password, first_name, last_name, date_of_birth, airline_name)
        )
        conn.commit()
        cursor.close()
        return redirect(url_for('login')) 
    
if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG', 'False').lower() == 'true', port=5001)