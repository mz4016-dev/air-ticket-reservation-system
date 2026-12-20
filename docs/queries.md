

—- under /search_flights, /flight_status

Search Upcoming Flights (/search_flights): Searches for 'upcoming' flights on a given departure date matching a departure and arrival airport name or city.

SELECT f.* 
FROM flight f 
JOIN airport dep ON f.departure_airport = dep.airport_name 
JOIN airport arr ON f.arrival_airport = arr.airport_name
WHERE (f.departure_airport = %s OR dep.airport_city = %s) 
AND (f.arrival_airport = %s OR arr.airport_city = %s) 
AND DATE(f.departure_time) = %s 
AND f.status = 'upcoming'


Flight Status (/flight_status): Finds flights matching an airline name, flight number, and either departure or arrival date.

SELECT * 
FROM flight 
WHERE airline_name = %s 
AND flight_num = %s 
AND (DATE(departure_time) = %s OR DATE(arrival_time) = %s) 

—- under /login, /register_customer, /register_agent, /register_staff

Login (/login): Checks the submitted username/email and MD5-hashed password against the table for the selected role (customer, booking_agent, or airline_staff).

-- Customer login
SELECT * FROM customer WHERE email = %s AND password = MD5(%s)

-- Booking agent login
SELECT * FROM booking_agent WHERE email = %s AND password = MD5(%s)

-- Airline staff login
SELECT * FROM airline_staff WHERE username = %s AND password = MD5(%s)


Register Customer (/register_customer): Checks whether the customer email is already registered, and if not, inserts the new customer with an MD5-hashed password.

SELECT * FROM customer WHERE email = %s

INSERT INTO customer (email, name, password, 
building_number, street, city, state, phone_number, passport_number, 
passport_expiration, passport_country, date_of_birth) 
VALUES (%s, %s, MD5(%s), %s, %s, %s, %s, %s, %s, %s, %s, %s)

Register Booking Agent (/register_agent): Checks if the email or booking_agent_id is already registered in booking_agent, and if not, inserts the new booking agent with an MD5-hashed password.

SELECT * FROM booking_agent WHERE email = %s

SELECT * FROM booking_agent WHERE booking_agent_id = %s

INSERT INTO booking_agent(email,password,booking_agent_id) VALUES(%s, MD5(%s),%s)

Register Airline Staff (/register_staff): Checks that the username is not already taken and that airline_name exists in airline, and if valid, inserts the new staff member with an MD5-hashed password. 

SELECT * FROM airline_staff WHERE username = %s

SELECT * FROM airline WHERE airline_name = %s

INSERT INTO airline_staff (username, password, first_name, last_name, date_of_birth, airline_name) VALUES (%s, MD5(%s), %s, %s, %s, %s)

—- under /purchase_ticket

Booking Agent Authorization & Customer Check: When a booking agent purchases a ticket, verify the agent works for that airline (booking_agent_work_for) and that the customer exists (customer).

SELECT * FROM booking_agent_work_for WHERE email = %s AND airline_name = %s

SELECT * FROM customer WHERE email = %s

Flight Status, Seat Capacity & Sold Count: Retrieves the flight's status and airplane seat count, and counts how many tickets have already been sold for that flight.

SELECT f.status, a.seats FROM flight f JOIN airplane a ON f.airline_name = a.airline_name AND f.airplane_id = a.airplane_id WHERE f.airline_name = %s AND f.flight_num = %s

SELECT COUNT(*) AS sold FROM ticket WHERE airline_name = %s AND flight_num = %s

Ticket & Purchase Insertion: Gets the next ticket_id from MAX(ticket_id), inserts the row into ticket, and records the purchase in purchases with CURDATE().

SELECT MAX(ticket_id) AS max_id FROM ticket

INSERT INTO ticket (ticket_id, airline_name, flight_num) VALUES (%s, %s, %s)

INSERT INTO purchases (ticket_id, customer_email, booking_agent_id, purchase_date) VALUES (%s, %s, %s, CURDATE())


—- under /customer_home

View My Flights: Retrieves tickets and flight/airport details purchased by the logged-in customer (defaulting to f.status = 'upcoming' when no date/source/destination filters are provided, plus optional date, source, and destination filters).

SELECT * FROM purchases p  
JOIN ticket t ON p.ticket_id = t.ticket_id 
JOIN flight f ON t.airline_name = f.airline_name 
AND t.flight_num = f.flight_num 
JOIN airport dep ON f.departure_airport = dep.airport_name 
JOIN airport arr ON f.arrival_airport = arr.airport_name 
WHERE p.customer_email = %s

Track My Spending (Custom Date Range): Calculates total spending and monthly spending (%Y-%m) for the customer between spend_start and spend_end

SELECT SUM(f.price) AS total_spent 
FROM purchases p 
JOIN ticket t ON p.ticket_id = t.ticket_id 
JOIN flight f ON t.airline_name = f.airline_name 
AND t.flight_num = f.flight_num 
WHERE p.customer_email = %s 
AND p.purchase_date BETWEEN %s AND %s

SELECT DATE_FORMAT(p.purchase_date, '%%Y-%%m') AS month, 
SUM(f.price) AS monthly_spent 
FROM purchases p 
JOIN ticket t ON p.ticket_id = t.ticket_id 
JOIN flight f ON t.airline_name = f.airline_name 
AND t.flight_num = f.flight_num
WHERE p.customer_email = %s AND p.purchase_date 
BETWEEN %s AND %s GROUP BY month ORDER BY month

Track My Spending (Default Range): Calculates total spending over the past 1 year and monthly spending (%Y-%m) over the past 6 months when no custom date range is entered.

SELECT SUM(f.price) AS total_spent
FROM purchases p JOIN ticket t 
ON p.ticket_id = t.ticket_id JOIN flight f 
ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num 
WHERE p.customer_email = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)

SELECT DATE_FORMAT(p.purchase_date, '%%Y-%%m') AS month, 
SUM(f.price) AS monthly_spent FROM purchases p 
JOIN ticket t ON p.ticket_id = t.ticket_id 
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num 
WHERE p.customer_email = %s AND p.purchase_date >= DATE_SUB(CURDATE(), 
INTERVAL 6 MONTH) GROUP BY month ORDER BY month


—- under /agent_home

View My Flights: Retrieves tickets and flight/airport details booked by the logged-in booking agent (defaulting to f.status = 'upcoming' when unfiltered, plus optional date, source, and destination filters).

SELECT * FROM purchases p 
JOIN ticket t ON p.ticket_id = t.ticket_id 
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num 
JOIN airport dep ON f.departure_airport = dep.airport_name 
JOIN airport arr ON f.arrival_airport = arr.airport_name 
WHERE p.booking_agent_id = %s

View My Commission (Custom Date Range): Computes total 10% commission, average commission per ticket, and total tickets sold by the agent between comm_start and comm_end

SELECT SUM(f.price * 0.10) AS total_commission,
AVG(f.price * 0.10) AS avg_commission,  
COUNT(p.ticket_id) AS total_tickets 
FROM purchases p  
JOIN ticket t ON p.ticket_id = t.ticket_id 
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num 
JOIN airport dep ON f.departure_airport = dep.airport_name 
JOIN airport arr ON f.arrival_airport = arr.airport_name 
WHERE p.booking_agent_id = %s 
AND p.purchase_date BETWEEN %s AND %s

View My Commission (Default Last 30 Days): Computes total 10% commission, average commission per ticket, and total tickets sold by the agent over the past 30 days

SELECT SUM(f.price * 0.10) AS total_commission, 
AVG(f.price * 0.10) AS avg_commission,  
COUNT(p.ticket_id) AS total_tickets FROM purchases p  
JOIN ticket t ON p.ticket_id = t.ticket_id 
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num 
JOIN airport dep ON f.departure_airport = dep.airport_name 
JOIN airport arr ON f.arrival_airport = arr.airport_name 
WHERE p.booking_agent_id = %s AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)

View Top Customers: Lists the top 5 customers by ticket count in the past 6 months and the top 5 customers by 10% commission in the past 1 year for this booking agent.

SELECT p.customer_email, 
COUNT(p.ticket_id) AS ticket_count 
FROM purchases p WHERE p.booking_agent_id = %s 
AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH) 
GROUP BY p.customer_email 
ORDER BY ticket_count DESC LIMIT 5

SELECT p.customer_email, 
ROUND(SUM(f.price * 0.10), 2) AS total_comm 
FROM purchases p 
JOIN ticket t ON p.ticket_id = t.ticket_id 
JOIN flight f ON t.airline_name = f.airline_name 
AND t.flight_num = f.flight_num 
WHERE p.booking_agent_id = %s 
AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) 
GROUP BY p.customer_email 
ORDER BY total_comm DESC LIMIT 5

—- under /staff_home

Staff Permission Lookup (get_staff_permissions): Retrieves permission types (Operator, Admin) assigned to the logged-in staff username.

SELECT permission_type 
FROM permission 
WHERE username = %s

View Airline Flights (/staff_home): Lists flights operated by the staff member's airline (defaulting to departure_time BETWEEN NOW() AND DATE_ADD(NOW(), INTERVAL 30 DAY) when unfiltered, with optional date, source, and destination filters).

SELECT f.*
FROM flight f
JOIN airport dep ON f.departure_airport = dep.airport_name
JOIN airport arr ON f.arrival_airport = arr.airport_name
WHERE f.airline_name = %s

View Flight Customers (/staff_home): Lists distinct customer details for passengers who purchased tickets on a selected airline flight.

SELECT DISTINCT c.email, c.name, c.phone_number, c.passport_number
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN customer c ON p.customer_email = c.email
WHERE t.airline_name = %s AND t.flight_num = %s


View Top Booking Agents (/staff_home): Lists the top 5 booking agents for the airline by tickets sold in the last month, tickets sold in the last year, and total 10% commission in the last year.

SELECT ba.email, p.booking_agent_id, COUNT(p.ticket_id) AS tickets_sold
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN booking_agent ba ON p.booking_agent_id = ba.booking_agent_id
WHERE t.airline_name = %s
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
GROUP BY ba.email, p.booking_agent_id
ORDER BY tickets_sold DESC
LIMIT 5

SELECT ba.email, p.booking_agent_id, COUNT(p.ticket_id) AS tickets_sold
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN booking_agent ba ON p.booking_agent_id = ba.booking_agent_id
WHERE t.airline_name = %s
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
GROUP BY ba.email, p.booking_agent_id
ORDER BY tickets_sold DESC
LIMIT 5

SELECT ba.email, p.booking_agent_id, ROUND(SUM(f.price * 0.10), 2) AS total_commission
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN booking_agent ba ON p.booking_agent_id = ba.booking_agent_id
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num
WHERE t.airline_name = %s
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
GROUP BY ba.email, p.booking_agent_id
ORDER BY total_commission DESC
LIMIT 5


Frequent Customers & Customer Flights (/staff_home): Finds the customer with the most tickets on the airline in the past year, and lists all flights taken by a given customer on that airline.

SELECT c.email, c.name, COUNT(p.ticket_id) AS trip_count
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN customer c ON p.customer_email = c.email
WHERE t.airline_name = %s
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
GROUP BY c.email, c.name
ORDER BY trip_count DESC
LIMIT 1

SELECT f.*
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num
WHERE t.airline_name = %s AND p.customer_email = %s

Ticket Sales Reports (/staff_home): Groups monthly ticket counts (%Y-%m) for the airline either between report_start and report_end or over the past 1 year.

-- Custom date range
SELECT DATE_FORMAT(p.purchase_date, '%%Y-%%m') AS month,
       COUNT(p.ticket_id) AS tickets_sold
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
WHERE t.airline_name = %s
  AND p.purchase_date BETWEEN %s AND %s
GROUP BY month
ORDER BY month

-- Default past 1 year
SELECT DATE_FORMAT(p.purchase_date, '%%Y-%%m') AS month,
       COUNT(p.ticket_id) AS tickets_sold
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
WHERE t.airline_name = %s
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
GROUP BY month
ORDER BY month

Direct vs. Indirect Revenue (/staff_home): Computes revenue from direct sales (booking_agent_id IS NULL) and indirect booking-agent sales (booking_agent_id IS NOT NULL) over the past 1 month and past 1 year.

-- Direct revenue (1 month)
SELECT SUM(f.price) AS direct_rev
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num
WHERE t.airline_name = %s
  AND p.booking_agent_id IS NULL
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)

-- Indirect revenue (1 month)
SELECT SUM(f.price) AS indirect_rev
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num
WHERE t.airline_name = %s
  AND p.booking_agent_id IS NOT NULL
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)

-- Direct revenue (1 year)
SELECT SUM(f.price) AS direct_rev
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num
WHERE t.airline_name = %s
  AND p.booking_agent_id IS NULL
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)

-- Indirect revenue (1 year)
SELECT SUM(f.price) AS indirect_rev
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num
WHERE t.airline_name = %s
  AND p.booking_agent_id IS NOT NULL
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)

Top Destinations & Airline Airplanes (/staff_home): Lists the top 3 arrival cities by ticket count over the past 3 months and past 1 year, and lists all airplanes owned by the airline. 

SELECT arr.airport_city,
       COUNT(p.ticket_id) AS visits
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num
JOIN airport arr ON f.arrival_airport = arr.airport_name
WHERE t.airline_name = %s
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 3 MONTH)
GROUP BY arr.airport_city
ORDER BY visits DESC
LIMIT 3

SELECT arr.airport_city,
       COUNT(p.ticket_id) AS visits
FROM purchases p
JOIN ticket t ON p.ticket_id = t.ticket_id
JOIN flight f ON t.airline_name = f.airline_name AND t.flight_num = f.flight_num
JOIN airport arr ON f.arrival_airport = arr.airport_name
WHERE t.airline_name = %s
  AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
GROUP BY arr.airport_city
ORDER BY visits DESC
LIMIT 3

SELECT *
FROM airplane
WHERE airline_name = %s

Change Flight Status (Operator — /change_flight_status): Confirms the flight belongs to the staff member's airline and updates its status

SELECT *
FROM flight
WHERE airline_name = %s AND flight_num = %s

UPDATE flight
SET status = %s
WHERE airline_name = %s AND flight_num = %s

Create New Flight (Admin — /create_flight): Checks that the flight number is not duplicated for the airline, the airplane belongs to the airline, and both departure and arrival airports exist, then inserts the new flight.

SELECT *
FROM flight
WHERE airline_name = %s AND flight_num = %s

SELECT *
FROM airplane
WHERE airline_name = %s AND airplane_id = %s

SELECT *
FROM airport
WHERE airport_name = %s

SELECT *
FROM airport
WHERE airport_name = %s

INSERT INTO flight (
  airline_name, flight_num, departure_airport, departure_time,
  arrival_airport, arrival_time, price, status, airplane_id
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)

Add Airplane (Admin — /add_airplane): Checks that airplane_id is not already used for the airline and inserts the new airplane with its seat count.

SELECT *
FROM airplane
WHERE airline_name = %s AND airplane_id = %s

INSERT INTO airplane (airline_name, airplane_id, seats)
VALUES (%s, %s, %s)


Add Airport (Admin — /add_airport): Checks that airport_name does not already exist and inserts the new airport and city.

SELECT *
FROM airport
WHERE airport_name = %s

INSERT INTO airport (airport_name, airport_city)
VALUES (%s, %s)

Grant Permission (Admin — /grant_permission): Verifies the target staff user belongs to the same airline and does not already hold the permission, then inserts the permission row.

SELECT *
FROM airline_staff
WHERE username = %s AND airline_name = %s

SELECT *
FROM permission
WHERE username = %s AND permission_type = %s

INSERT INTO permission (username, permission_type)
VALUES (%s, %s)

Add Booking Agent (Admin — /add_booking_agent): Checks that the booking agent email exists in booking_agent and is not already linked in booking_agent_work_for for the airline, then inserts the association.

SELECT *
FROM booking_agent
WHERE email = %s

SELECT *
FROM booking_agent_work_for
WHERE email = %s AND airline_name = %s

INSERT INTO booking_agent_work_for (email, airline_name)
VALUES (%s, %s)















