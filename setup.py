"""
Setup script for Billing System
Run this once to initialize everything
"""

import os
import sqlite3
from billing_system import BillingSystem

def setup_billing_system():
    """Initialize the billing system"""
    print("=" * 60)
    print("BILLING SYSTEM SETUP")
    print("=" * 60)
    
    # Create database
    print("\n1. Creating database...")
    system = BillingSystem()
    print("   ✓ Database created successfully!")
    
    # Add sample company
    print("\n2. Adding sample company...")
    company_id = system.company.add_company(
        name="ANVITH INDUSTRY",
        gst_number="24AACFA3678G1Z6",
        address="C-149 MEDODA TELEPHONE EXCHANGE STREET",
        city="LODHIKA",
        state="METODA",
        pin_code="360021",
        phone="+91-9876543210",
        email="contact@anvith.com",
        bank_name="BANK OF INDIA",
        account_number="1234567890",
        ifsc_code="BKID0001234"
    )
    print(f"   ✓ Company added! ID: {company_id}")
    
    # Add sample customers
    print("\n3. Adding sample customers...")
    customer1 = system.customer.add_customer(
        name="SICEIR INDIA PRIVATE LIMITED",
        phone="9876543210",
        email="customer@siceir.com",
        gst_number="02311DZ901",
        address="Delhi",
        city="Delhi",
        state="Delhi",
        pin_code="110001"
    )
    print(f"   ✓ Customer 1 added! ID: {customer1}")
    
    customer2 = system.customer.add_customer(
        name="ABC MANUFACTURING CO.",
        phone="9988776655",
        email="abc@manufacturing.com",
        gst_number="22AABCU9603R1ZM",
        address="Mumbai",
        city="Mumbai",
        state="Maharashtra",
        pin_code="400001"
    )
    print(f"   ✓ Customer 2 added! ID: {customer2}")
    
    # Add sample products
    print("\n4. Adding sample products...")
    product1 = system.product.add_product(
        name="ZINC OXIDE",
        description="Industrial Grade Zinc Oxide",
        gst_rate="18%"
    )
    print(f"   ✓ Product 1 added! ID: {product1}")
    
    product2 = system.product.add_product(
        name="STEEL SHEETS",
        description="Premium Quality Steel Sheets",
        gst_rate="12%"
    )
    print(f"   ✓ Product 2 added! ID: {product2}")
    
    product3 = system.product.add_product(
        name="COPPER WIRE",
        description="High Quality Copper Wire",
        gst_rate="18%"
    )
    print(f"   ✓ Product 3 added! ID: {product3}")
    
    print("\n" + "=" * 60)
    print("SETUP COMPLETED SUCCESSFULLY!")
    print("=" * 60)
    print("\nYou can now:")
    print("  1. Run: python app.py")
    print("  2. Open: http://localhost:5000")
    print("  3. Start creating invoices!")
    print("=" * 60)

if __name__ == "__main__":
    setup_billing_system()