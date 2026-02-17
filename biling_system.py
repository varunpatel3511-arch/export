"""
GST Billing Software System
Supports multiple payment methods and automatic GST calculation
"""

import sqlite3
from datetime import datetime, date
from decimal import Decimal
from typing import List, Dict, Optional, Tuple
from enum import Enum
import json

# ==================== ENUMS & CONSTANTS ====================

class PaymentMethod(Enum):
    CASH = "Cash"
    CHECK = "Check"
    CREDIT_CARD = "Credit Card"
    DEBIT_CARD = "Debit Card"
    NET_BANKING = "Net Banking"
    BANK_TRANSFER = "Bank Transfer"
    UPI = "UPI"
    WALLET = "Digital Wallet"
    EMI = "EMI"

class InvoiceStatus(Enum):
    DRAFT = "Draft"
    ISSUED = "Issued"
    PAID = "Paid"
    PARTIAL = "Partial"
    OVERDUE = "Overdue"
    CANCELLED = "Cancelled"

GST_RATES = {
    "0%": Decimal("0.00"),
    "5%": Decimal("5.00"),
    "12%": Decimal("12.00"),
    "18%": Decimal("18.00"),
    "28%": Decimal("28.00"),
}

# ==================== DATABASE SETUP ====================

class DatabaseManager:
    """Handles all database operations"""
    
    def __init__(self, db_name: str = "billing_system.db"):
        self.db_name = db_name
        self.init_database()
    
    def init_database(self):
        """Initialize database with all required tables"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        # Company Details Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS company (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                gst_number TEXT UNIQUE NOT NULL,
                address TEXT,
                city TEXT,
                state TEXT,
                pin_code TEXT,
                phone TEXT,
                email TEXT,
                bank_name TEXT,
                account_number TEXT,
                ifsc_code TEXT,
                created_at TIMESTAMP
            )
        ''')
        
        # Customers Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                gst_number TEXT UNIQUE,
                email TEXT,
                phone TEXT,
                address TEXT,
                city TEXT,
                state TEXT,
                pin_code TEXT,
                created_at TIMESTAMP,
                UNIQUE(name, phone)
            )
        ''')
        
        # Products/Items Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT,
                gst_rate DECIMAL(5, 2) NOT NULL DEFAULT 0,
                created_at TIMESTAMP
            )
        ''')
        
        # Invoices Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_number TEXT UNIQUE NOT NULL,
                customer_id INTEGER NOT NULL,
                company_id INTEGER NOT NULL,
                invoice_date DATE NOT NULL,
                due_date DATE,
                status TEXT DEFAULT 'Draft',
                sub_total DECIMAL(15, 2) NOT NULL,
                total_gst DECIMAL(15, 2) NOT NULL DEFAULT 0,
                grand_total DECIMAL(15, 2) NOT NULL,
                notes TEXT,
                terms TEXT,
                created_at TIMESTAMP,
                updated_at TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(id),
                FOREIGN KEY (company_id) REFERENCES company(id)
            )
        ''')
        
        # Invoice Items Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS invoice_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity DECIMAL(10, 2) NOT NULL,
                unit_price DECIMAL(15, 2) NOT NULL,
                gst_rate DECIMAL(5, 2) NOT NULL,
                item_total DECIMAL(15, 2) NOT NULL,
                gst_amount DECIMAL(15, 2) NOT NULL,
                line_total DECIMAL(15, 2) NOT NULL,
                created_at TIMESTAMP,
                FOREIGN KEY (invoice_id) REFERENCES invoices(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        ''')
        
        # Payments Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER NOT NULL,
                amount DECIMAL(15, 2) NOT NULL,
                payment_method TEXT NOT NULL,
                payment_date DATE NOT NULL,
                reference_number TEXT,
                notes TEXT,
                created_at TIMESTAMP,
                FOREIGN KEY (invoice_id) REFERENCES invoices(id)
            )
        ''')
        
        # Payment Methods Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS payment_methods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                description TEXT,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP
            )
        ''')
        
        # Tax Summary Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tax_summary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER UNIQUE NOT NULL,
                taxable_amount DECIMAL(15, 2) NOT NULL,
                tax_0_percent DECIMAL(15, 2) DEFAULT 0,
                tax_5_percent DECIMAL(15, 2) DEFAULT 0,
                tax_12_percent DECIMAL(15, 2) DEFAULT 0,
                tax_18_percent DECIMAL(15, 2) DEFAULT 0,
                tax_28_percent DECIMAL(15, 2) DEFAULT 0,
                total_tax DECIMAL(15, 2) NOT NULL,
                created_at TIMESTAMP,
                FOREIGN KEY (invoice_id) REFERENCES invoices(id)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def get_connection(self):
        """Get database connection"""
        return sqlite3.connect(self.db_name)
    
    def execute_query(self, query: str, params: tuple = ()):
        """Execute a query"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        conn.close()
    
    def fetch_one(self, query: str, params: tuple = ()):
        """Fetch single record"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        result = cursor.fetchone()
        conn.close()
        return result
    
    def fetch_all(self, query: str, params: tuple = ()):
        """Fetch multiple records"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        results = cursor.fetchall()
        conn.close()
        return results

# ==================== COMPANY MANAGEMENT ====================

class CompanyManager:
    """Manage company details"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def add_company(self, name: str, gst_number: str, address: str, 
                   city: str, state: str, pin_code: str, phone: str, 
                   email: str, bank_name: str = None, 
                   account_number: str = None, ifsc_code: str = None) -> int:
        """Add company details"""
        query = '''
            INSERT INTO company (name, gst_number, address, city, state, 
                                pin_code, phone, email, bank_name, 
                                account_number, ifsc_code, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        params = (name, gst_number, address, city, state, pin_code, 
                 phone, email, bank_name, account_number, ifsc_code, 
                 datetime.now())
        self.db.execute_query(query, params)
        
        result = self.db.fetch_one('SELECT id FROM company WHERE gst_number = ?', 
                                  (gst_number,))
        return result[0] if result else None
    
    def get_company(self, company_id: int) -> Dict:
        """Get company details"""
        query = 'SELECT * FROM company WHERE id = ?'
        result = self.db.fetch_one(query, (company_id,))
        
        if result:
            return {
                'id': result[0],
                'name': result[1],
                'gst_number': result[2],
                'address': result[3],
                'city': result[4],
                'state': result[5],
                'pin_code': result[6],
                'phone': result[7],
                'email': result[8],
                'bank_name': result[9],
                'account_number': result[10],
                'ifsc_code': result[11],
                'created_at': result[12]
            }
        return None

# ==================== CUSTOMER MANAGEMENT ====================

class CustomerManager:
    """Manage customers"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def add_customer(self, name: str, phone: str, email: str = None, 
                    gst_number: str = None, address: str = None, 
                    city: str = None, state: str = None, 
                    pin_code: str = None) -> int:
        """Add new customer"""
        query = '''
            INSERT INTO customers (name, phone, email, gst_number, 
                                  address, city, state, pin_code, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        params = (name, phone, email, gst_number, address, city, state, 
                 pin_code, datetime.now())
        self.db.execute_query(query, params)
        
        result = self.db.fetch_one(
            'SELECT id FROM customers WHERE name = ? AND phone = ?', 
            (name, phone))
        return result[0] if result else None
    
    def get_customer(self, customer_id: int) -> Dict:
        """Get customer details"""
        query = 'SELECT * FROM customers WHERE id = ?'
        result = self.db.fetch_one(query, (customer_id,))
        
        if result:
            return {
                'id': result[0],
                'name': result[1],
                'gst_number': result[2],
                'email': result[3],
                'phone': result[4],
                'address': result[5],
                'city': result[6],
                'state': result[7],
                'pin_code': result[8],
                'created_at': result[9]
            }
        return None
    
    def list_customers(self) -> List[Dict]:
        """List all customers"""
        query = 'SELECT * FROM customers ORDER BY name'
        results = self.db.fetch_all(query)
        
        customers = []
        for result in results:
            customers.append({
                'id': result[0],
                'name': result[1],
                'gst_number': result[2],
                'email': result[3],
                'phone': result[4],
                'address': result[5],
                'city': result[6],
                'state': result[7],
                'pin_code': result[8]
            })
        return customers

# ==================== PRODUCT MANAGEMENT ====================

class ProductManager:
    """Manage products/items"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def add_product(self, name: str, description: str = None, 
                   gst_rate: str = "0%") -> int:
        """Add product"""
        gst_decimal = GST_RATES.get(gst_rate, Decimal("0"))
        
        query = '''
            INSERT INTO products (name, description, gst_rate, created_at)
            VALUES (?, ?, ?, ?)
        '''
        params = (name, description, gst_decimal, datetime.now())
        self.db.execute_query(query, params)
        
        result = self.db.fetch_one('SELECT id FROM products WHERE name = ?', 
                                  (name,))
        return result[0] if result else None
    
    def get_product(self, product_id: int) -> Dict:
        """Get product details"""
        query = 'SELECT * FROM products WHERE id = ?'
        result = self.db.fetch_one(query, (product_id,))
        
        if result:
            return {
                'id': result[0],
                'name': result[1],
                'description': result[2],
                'gst_rate': result[3],
                'created_at': result[4]
            }
        return None
    
    def list_products(self) -> List[Dict]:
        """List all products"""
        query = 'SELECT * FROM products ORDER BY name'
        results = self.db.fetch_all(query)
        
        products = []
        for result in results:
            products.append({
                'id': result[0],
                'name': result[1],
                'description': result[2],
                'gst_rate': result[3],
                'created_at': result[4]
            })
        return products

# ==================== INVOICE MANAGEMENT ====================

class InvoiceManager:
    """Manage invoices with GST calculation"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def generate_invoice_number(self) -> str:
        """Generate unique invoice number"""
        query = 'SELECT COUNT(*) FROM invoices'
        result = self.db.fetch_one(query)
        count = result[0] + 1 if result else 1
        return f"INV-{date.today().year}-{count:06d}"
    
    def create_invoice(self, customer_id: int, company_id: int, 
                      invoice_date: date = None, due_date: date = None, 
                      notes: str = None, terms: str = None) -> int:
        """Create new invoice"""
        invoice_date = invoice_date or date.today()
        
        query = '''
            INSERT INTO invoices (invoice_number, customer_id, company_id, 
                                 invoice_date, due_date, status, sub_total, 
                                 total_gst, grand_total, notes, terms, 
                                 created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        invoice_number = self.generate_invoice_number()
        params = (invoice_number, customer_id, company_id, invoice_date, 
                 due_date, InvoiceStatus.DRAFT.value, Decimal("0"), 
                 Decimal("0"), Decimal("0"), notes, terms, 
                 datetime.now(), datetime.now())
        
        self.db.execute_query(query, params)
        
        result = self.db.fetch_one(
            'SELECT id FROM invoices WHERE invoice_number = ?', 
            (invoice_number,))
        return result[0] if result else None
    
    def add_invoice_item(self, invoice_id: int, product_id: int, 
                        quantity: Decimal, unit_price: Decimal) -> int:
        """Add item to invoice with GST calculation"""
        
        # Get product details
        product = self.db.fetch_one(
            'SELECT gst_rate FROM products WHERE id = ?', 
            (product_id,))
        
        if not product:
            return None
        
        gst_rate = Decimal(str(product[0]))
        
        # Calculate amounts
        item_total = quantity * unit_price
        gst_amount = (item_total * gst_rate) / Decimal("100")
        line_total = item_total + gst_amount
        
        # Insert invoice item
        query = '''
            INSERT INTO invoice_items (invoice_id, product_id, quantity, 
                                      unit_price, gst_rate, item_total, 
                                      gst_amount, line_total, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        params = (invoice_id, product_id, quantity, unit_price, gst_rate, 
                 item_total, gst_amount, line_total, datetime.now())
        
        self.db.execute_query(query, params)
        
        # Update invoice totals
        self.update_invoice_totals(invoice_id)
        
        result = self.db.fetch_one(
            'SELECT id FROM invoice_items WHERE invoice_id = ? ORDER BY id DESC LIMIT 1', 
            (invoice_id,))
        return result[0] if result else None
    
    def update_invoice_totals(self, invoice_id: int):
        """Update invoice totals and GST"""
        
        # Get all items for invoice
        query = '''
            SELECT SUM(item_total) as sub_total, SUM(gst_amount) as total_gst, 
                   SUM(line_total) as grand_total
            FROM invoice_items WHERE invoice_id = ?
        '''
        result = self.db.fetch_one(query, (invoice_id,))
        
        if result:
            sub_total = Decimal(str(result[0])) if result[0] else Decimal("0")
            total_gst = Decimal(str(result[1])) if result[1] else Decimal("0")
            grand_total = Decimal(str(result[2])) if result[2] else Decimal("0")
        else:
            sub_total = total_gst = grand_total = Decimal("0")
        
        # Update invoice
        update_query = '''
            UPDATE invoices 
            SET sub_total = ?, total_gst = ?, grand_total = ?, updated_at = ?
            WHERE id = ?
        '''
        self.db.execute_query(update_query, 
                            (sub_total, total_gst, grand_total, 
                             datetime.now(), invoice_id))
        
        # Create/Update tax summary
        self.update_tax_summary(invoice_id)
    
    def update_tax_summary(self, invoice_id: int):
        """Calculate and store tax summary by rate"""
        
        query = '''
            SELECT SUM(item_total) as taxable_amount,
                   SUM(CASE WHEN gst_rate = 0 THEN gst_amount ELSE 0 END) as tax_0,
                   SUM(CASE WHEN gst_rate = 5 THEN gst_amount ELSE 0 END) as tax_5,
                   SUM(CASE WHEN gst_rate = 12 THEN gst_amount ELSE 0 END) as tax_12,
                   SUM(CASE WHEN gst_rate = 18 THEN gst_amount ELSE 0 END) as tax_18,
                   SUM(CASE WHEN gst_rate = 28 THEN gst_amount ELSE 0 END) as tax_28,
                   SUM(gst_amount) as total_tax
            FROM invoice_items WHERE invoice_id = ?
        '''
        result = self.db.fetch_one(query, (invoice_id,))
        
        if result:
            taxable = Decimal(str(result[0])) if result[0] else Decimal("0")
            tax_0 = Decimal(str(result[1])) if result[1] else Decimal("0")
            tax_5 = Decimal(str(result[2])) if result[2] else Decimal("0")
            tax_12 = Decimal(str(result[3])) if result[3] else Decimal("0")
            tax_18 = Decimal(str(result[4])) if result[4] else Decimal("0")
            tax_28 = Decimal(str(result[5])) if result[5] else Decimal("0")
            total_tax = Decimal(str(result[6])) if result[6] else Decimal("0")
            
            # Check if exists
            existing = self.db.fetch_one(
                'SELECT id FROM tax_summary WHERE invoice_id = ?', 
                (invoice_id,))
            
            if existing:
                update_query = '''
                    UPDATE tax_summary 
                    SET taxable_amount = ?, tax_0_percent = ?, tax_5_percent = ?, 
                        tax_12_percent = ?, tax_18_percent = ?, tax_28_percent = ?, 
                        total_tax = ?
                    WHERE invoice_id = ?
                '''
                self.db.execute_query(update_query, 
                                    (taxable, tax_0, tax_5, tax_12, tax_18, 
                                     tax_28, total_tax, invoice_id))
            else:
                insert_query = '''
                    INSERT INTO tax_summary (invoice_id, taxable_amount, 
                                            tax_0_percent, tax_5_percent, 
                                            tax_12_percent, tax_18_percent, 
                                            tax_28_percent, total_tax, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                '''
                self.db.execute_query(insert_query, 
                                    (invoice_id, taxable, tax_0, tax_5, tax_12, 
                                     tax_18, tax_28, total_tax, datetime.now()))
    
    def get_invoice(self, invoice_id: int) -> Dict:
        """Get invoice with details"""
        query = 'SELECT * FROM invoices WHERE id = ?'
        result = self.db.fetch_one(query, (invoice_id,))
        
        if not result:
            return None
        
        invoice = {
            'id': result[0],
            'invoice_number': result[1],
            'customer_id': result[2],
            'company_id': result[3],
            'invoice_date': result[4],
            'due_date': result[5],
            'status': result[6],
            'sub_total': float(result[7]),
            'total_gst': float(result[8]),
            'grand_total': float(result[9]),
            'notes': result[10],
            'terms': result[11],
            'created_at': result[12],
            'updated_at': result[13],
            'items': self.get_invoice_items(invoice_id),
            'payments': self.get_invoice_payments(invoice_id)
        }
        return invoice
    
    def get_invoice_items(self, invoice_id: int) -> List[Dict]:
        """Get items for invoice"""
        query = '''
            SELECT ii.*, p.name FROM invoice_items ii
            JOIN products p ON ii.product_id = p.id
            WHERE ii.invoice_id = ?
            ORDER BY ii.id
        '''
        results = self.db.fetch_all(query, (invoice_id,))
        
        items = []
        for result in results:
            items.append({
                'id': result[0],
                'product_id': result[2],
                'product_name': result[9],
                'quantity': float(result[3]),
                'unit_price': float(result[4]),
                'gst_rate': float(result[5]),
                'item_total': float(result[6]),
                'gst_amount': float(result[7]),
                'line_total': float(result[8])
            })
        return items
    
    def get_invoice_payments(self, invoice_id: int) -> List[Dict]:
        """Get payments for invoice"""
        query = 'SELECT * FROM payments WHERE invoice_id = ? ORDER BY payment_date'
        results = self.db.fetch_all(query, (invoice_id,))
        
        payments = []
        for result in results:
            payments.append({
                'id': result[0],
                'amount': float(result[2]),
                'payment_method': result[3],
                'payment_date': result[4],
                'reference_number': result[5],
                'notes': result[6]
            })
        return payments

# ==================== PAYMENT MANAGEMENT ====================

class PaymentManager:
    """Manage payments"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def add_payment(self, invoice_id: int, amount: Decimal, 
                   payment_method: PaymentMethod, payment_date: date = None,
                   reference_number: str = None, notes: str = None) -> int:
        """Record payment"""
        payment_date = payment_date or date.today()
        
        query = '''
            INSERT INTO payments (invoice_id, amount, payment_method, 
                                 payment_date, reference_number, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        '''
        params = (invoice_id, amount, payment_method.value, payment_date, 
                 reference_number, notes, datetime.now())
        
        self.db.execute_query(query, params)
        
        # Update invoice status
        self.update_invoice_status(invoice_id)
        
        result = self.db.fetch_one(
            'SELECT id FROM payments WHERE invoice_id = ? ORDER BY id DESC LIMIT 1', 
            (invoice_id,))
        return result[0] if result else None
    
    def update_invoice_status(self, invoice_id: int):
        """Update invoice status based on payments"""
        
        # Get invoice total
        invoice_query = 'SELECT grand_total FROM invoices WHERE id = ?'
        invoice_result = self.db.fetch_one(invoice_query, (invoice_id,))
        
        if not invoice_result:
            return
        
        grand_total = Decimal(str(invoice_result[0]))
        
        # Get total payments
        payment_query = 'SELECT SUM(amount) FROM payments WHERE invoice_id = ?'
        payment_result = self.db.fetch_one(payment_query, (invoice_id,))
        
        total_paid = Decimal(str(payment_result[0])) if payment_result[0] else Decimal("0")
        
        # Determine status
        if total_paid == Decimal("0"):
            status = InvoiceStatus.ISSUED.value
        elif total_paid >= grand_total:
            status = InvoiceStatus.PAID.value
        elif total_paid > Decimal("0"):
            status = InvoiceStatus.PARTIAL.value
        else:
            status = InvoiceStatus.ISSUED.value
        
        # Update invoice
        update_query = 'UPDATE invoices SET status = ?, updated_at = ? WHERE id = ?'
        self.db.execute_query(update_query, (status, datetime.now(), invoice_id))
    
    def get_payment_methods(self) -> List[str]:
        """Get available payment methods"""
        return [method.value for method in PaymentMethod]

# ==================== REPORTING ====================

class ReportManager:
    """Generate reports and analytics"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def get_invoice_summary(self, invoice_id: int) -> Dict:
        """Get complete invoice summary"""
        query = '''
            SELECT i.invoice_number, i.invoice_date, i.status,
                   c.name as customer_name, c.gst_number as customer_gst,
                   c.address, c.city, c.state, c.pin_code,
                   comp.name as company_name, comp.gst_number as company_gst,
                   comp.address as company_address, comp.city as company_city,
                   comp.state as company_state, comp.phone, comp.email,
                   i.sub_total, i.total_gst, i.grand_total
            FROM invoices i
            JOIN customers c ON i.customer_id = c.id
            JOIN company comp ON i.company_id = comp.id
            WHERE i.id = ?
        '''
        result = self.db.fetch_one(query, (invoice_id,))
        
        if not result:
            return None
        
        # Get tax breakdown
        tax_query = '''
            SELECT tax_0_percent, tax_5_percent, tax_12_percent, 
                   tax_18_percent, tax_28_percent
            FROM tax_summary WHERE invoice_id = ?
        '''
        tax_result = self.db.fetch_one(tax_query, (invoice_id,))
        
        return {
            'invoice_number': result[0],
            'invoice_date': result[1],
            'status': result[2],
            'customer': {
                'name': result[3],
                'gst_number': result[4],
                'address': result[5],
                'city': result[6],
                'state': result[7],
                'pin_code': result[8]
            },
            'company': {
                'name': result[9],
                'gst_number': result[10],
                'address': result[11],
                'city': result[12],
                'state': result[13],
                'phone': result[14],
                'email': result[15]
            },
            'totals': {
                'sub_total': float(result[16]),
                'total_gst': float(result[17]),
                'grand_total': float(result[18])
            },
            'tax_breakdown': {
                '0%': float(tax_result[0]) if tax_result else 0,
                '5%': float(tax_result[1]) if tax_result else 0,
                '12%': float(tax_result[2]) if tax_result else 0,
                '18%': float(tax_result[3]) if tax_result else 0,
                '28%': float(tax_result[4]) if tax_result else 0
            }
        }
    
    def get_daily_sales(self, start_date: date, end_date: date) -> Dict:
        """Get daily sales report"""
        query = '''
            SELECT DATE(invoice_date) as date, 
                   COUNT(*) as invoice_count,
                   SUM(grand_total) as total_sales,
                   SUM(total_gst) as total_tax
            FROM invoices
            WHERE invoice_date BETWEEN ? AND ? AND status IN (?, ?)
            GROUP BY DATE(invoice_date)
            ORDER BY DATE(invoice_date)
        '''
        results = self.db.fetch_all(query, 
                                   (start_date, end_date, 
                                    InvoiceStatus.ISSUED.value, 
                                    InvoiceStatus.PAID.value))
        
        data = []
        for result in results:
            data.append({
                'date': result[0],
                'invoice_count': result[1],
                'total_sales': float(result[2]),
                'total_tax': float(result[3])
            })
        return data
    
    def get_gst_report(self, start_date: date, end_date: date) -> Dict:
        """Get GST breakdown report"""
        query = '''
            SELECT SUM(tax_0_percent) as tax_0,
                   SUM(tax_5_percent) as tax_5,
                   SUM(tax_12_percent) as tax_12,
                   SUM(tax_18_percent) as tax_18,
                   SUM(tax_28_percent) as tax_28,
                   SUM(total_tax) as total_tax,
                   SUM(taxable_amount) as taxable_amount
            FROM tax_summary ts
            JOIN invoices i ON ts.invoice_id = i.id
            WHERE i.invoice_date BETWEEN ? AND ? AND i.status IN (?, ?)
        '''
        result = self.db.fetch_one(query, 
                                  (start_date, end_date, 
                                   InvoiceStatus.ISSUED.value, 
                                   InvoiceStatus.PAID.value))
        
        if not result:
            return {}
        
        return {
            '0%': float(result[0]) if result[0] else 0,
            '5%': float(result[1]) if result[1] else 0,
            '12%': float(result[2]) if result[2] else 0,
            '18%': float(result[3]) if result[3] else 0,
            '28%': float(result[4]) if result[4] else 0,
            'total_tax': float(result[5]) if result[5] else 0,
            'taxable_amount': float(result[6]) if result[6] else 0
        }
    
    def get_pending_invoices(self) -> List[Dict]:
        """Get all unpaid/partial invoices"""
        query = '''
            SELECT i.id, i.invoice_number, i.invoice_date, i.due_date,
                   c.name as customer_name, i.grand_total, i.status,
                   COALESCE(SUM(p.amount), 0) as paid_amount
            FROM invoices i
            JOIN customers c ON i.customer_id = c.id
            LEFT JOIN payments p ON i.id = p.invoice_id
            WHERE i.status IN (?, ?)
            GROUP BY i.id
            ORDER BY i.due_date
        '''
        results = self.db.fetch_all(query, 
                                   (InvoiceStatus.ISSUED.value, 
                                    InvoiceStatus.PARTIAL.value))
        
        data = []
        for result in results:
            data.append({
                'id': result[0],
                'invoice_number': result[1],
                'invoice_date': result[2],
                'due_date': result[3],
                'customer_name': result[4],
                'grand_total': float(result[5]),
                'status': result[6],
                'paid_amount': float(result[7]),
                'outstanding': float(result[5]) - float(result[7])
            })
        return data

# ==================== EXPORT FUNCTIONALITY ====================

class ExportManager:
    """Export invoices and reports"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def export_to_json(self, invoice_id: int, filename: str = None) -> str:
        """Export invoice to JSON"""
        report_manager = ReportManager(self.db)
        invoice_manager = InvoiceManager(self.db)
        
        summary = report_manager.get_invoice_summary(invoice_id)
        invoice = invoice_manager.get_invoice(invoice_id)
        
        export_data = {
            'invoice': summary,
            'items': invoice['items'],
            'payments': invoice['payments']
        }
        
        if filename is None:
            filename = f"invoice_{summary['invoice_number']}.json"
        
        with open(filename, 'w') as f:
            json.dump(export_data, f, indent=4, default=str)
        
        return filename
    
    def export_to_csv(self, invoices_list: List[int], filename: str = None) -> str:
        """Export multiple invoices to CSV"""
        import csv
        
        if filename is None:
            filename = f"invoices_export_{date.today()}.csv"
        
        with open(filename, 'w', newline='') as csvfile:
            fieldnames = ['Invoice#', 'Date', 'Customer', 'Amount', 'Tax', 'Total', 'Status']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            
            for invoice_id in invoices_list:
                query = '''
                    SELECT i.invoice_number, i.invoice_date, c.name,
                           i.sub_total, i.total_gst, i.grand_total, i.status
                    FROM invoices i
                    JOIN customers c ON i.customer_id = c.id
                    WHERE i.id = ?
                '''
                result = self.db.fetch_one(query, (invoice_id,))
                
                if result:
                    writer.writerow({
                        'Invoice#': result[0],
                        'Date': result[1],
                        'Customer': result[2],
                        'Amount': f"₹{result[3]:.2f}",
                        'Tax': f"₹{result[4]:.2f}",
                        'Total': f"₹{result[5]:.2f}",
                        'Status': result[6]
                    })
        
        return filename

# ==================== MAIN APPLICATION ====================

class BillingSystem:
    """Main Billing System"""
    
    def __init__(self, db_name: str = "billing_system.db"):
        self.db = DatabaseManager(db_name)
        self.company = CompanyManager(self.db)
        self.customer = CustomerManager(self.db)
        self.product = ProductManager(self.db)
        self.invoice = InvoiceManager(self.db)
        self.payment = PaymentManager(self.db)
        self.report = ReportManager(self.db)
        self.export = ExportManager(self.db)

# ==================== EXAMPLE USAGE ====================

def demo():
    """Demo usage of billing system"""
    
    # Initialize system
    system = BillingSystem()
    
    print("=" * 60)
    print("ANVITH INDUSTRY - GST BILLING SYSTEM DEMO")
    print("=" * 60)
    
    # 1. Setup Company
    print("\n1. Setting up Company Details...")
    company_id = system.company.add_company(
        name="ANVITH INDUSTRY",
        gst_number="24AACFA3678G1Z6",
        address="C-149 MEDODA TELEPHONE EXCHANGE STREET",
        city="LODHIKA",
        state="METODA",
        pin_code="360021",
        phone="9876543210",
        email="contact@anvith.com",
        bank_name="BANK OF INDIA",
        account_number="1234567890",
        ifsc_code="BKID0001234"
    )
    print(f"Company ID: {company_id}")
    
    # 2. Add Customers
    print("\n2. Adding Customers...")
    customer_id = system.customer.add_customer(
        name="SICEIR INDIA PRIVATE LIMITED",
        phone="9876543210",
        email="customer@siceir.com",
        gst_number="02311DZ901",
        address="DELHI",
        city="DELHI",
        state="DELHI",
        pin_code="110001"
    )
    print(f"Customer ID: {customer_id}")
    
    # 3. Add Products
    print("\n3. Adding Products...")
    product_ids = []
    
    prod1 = system.product.add_product(
        name="ZINC OXIDE",
        description="Industrial Grade",
        gst_rate="18%"
    )
    product_ids.append(prod1)
    print(f"Product 1 (ZINC OXIDE) ID: {prod1}")
    
    prod2 = system.product.add_product(
        name="STEEL SHEETS",
        description="Premium Quality",
        gst_rate="12%"
    )
    product_ids.append(prod2)
    print(f"Product 2 (STEEL SHEETS) ID: {prod2}")
    
    # 4. Create Invoice
    print("\n4. Creating Invoice...")
    invoice_id = system.invoice.create_invoice(
        customer_id=customer_id,
        company_id=company_id,
        invoice_date=date(2025, 12, 15),
        due_date=date(2026, 1, 15),
        notes="Thank you for your business",
        terms="Payment terms: Net 30 days"
    )
    print(f"Invoice ID: {invoice_id}")
    
    # 5. Add Invoice Items
    print("\n5. Adding Invoice Items...")
    system.invoice.add_invoice_item(
        invoice_id=invoice_id,
        product_id=product_ids[0],
        quantity=Decimal("18000"),
        unit_price=Decimal("843")
    )
    print("Item 1 added: ZINC OXIDE - 18000 units @ ₹843")
    
    # 6. Get Invoice Details
    print("\n6. Invoice Summary:")
    invoice = system.invoice.get_invoice(invoice_id)
    print(f"Invoice #: {invoice['invoice_number']}")
    print(f"Status: {invoice['status']}")
    print(f"Sub Total: ₹{invoice['sub_total']:.2f}")
    print(f"Total GST: ₹{invoice['total_gst']:.2f}")
    print(f"Grand Total: ₹{invoice['grand_total']:.2f}")
    
    print("\nItems:")
    for item in invoice['items']:
        print(f"  - {item['product_name']}: {item['quantity']} @ ₹{item['unit_price']} "
              f"(GST: {item['gst_rate']}%) = ₹{item['line_total']:.2f}")
    
    # 7. Record Payment
    print("\n7. Recording Payment...")
    system.payment.add_payment(
        invoice_id=invoice_id,
        amount=Decimal(str(invoice['grand_total'])),
        payment_method=PaymentMethod.NET_BANKING,
        payment_date=date(2025, 12, 20),
        reference_number="REF-12345"
    )
    print("Payment recorded successfully")
    
    # 8. Generate Reports
    print("\n8. GST Report for Month:")
    gst_report = system.report.get_gst_report(
        start_date=date(2025, 12, 1),
        end_date=date(2025, 12, 31)
    )
    print("GST Breakdown:")
    for rate, amount in gst_report.items():
        if rate != 'taxable_amount':
            print(f"  {rate}: ₹{amount:.2f}")
    
    # 9. Export Invoice
    print("\n9. Exporting Invoice...")
    json_file = system.export.export_to_json(invoice_id)
    print(f"Invoice exported to: {json_file}")
    
    print("\n" + "=" * 60)
    print("DEMO COMPLETED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    demo()