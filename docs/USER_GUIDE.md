# User Guide

Inventory Management System, maintained version (branch `maintenance/all-mrs`).

For installation, see `README.md`. Open the application at `http://localhost:5173`.

The menu items you see depend on your permissions.

## 1. Signing in

1. Enter your username and password, then press **Login**.
2. If you see **Account On Hold**, write the reason and press **Send Resume Request**. An administrator must approve it.

<!-- ![Login](images/01-login.png) -->

## 2. Dashboard

Shows summaries such as sales, purchases, current stock, outstanding balances and net profit or loss. Administrators choose which sections each user sees.

<!-- ![Dashboard](images/02-dashboard.png) -->

## 3. Initial setup

Add data in this order: units, categories, parties, products, then purchases.

- **Units** (Products > Units): enter a name, short name and type. Use **Integer** for countable items and **Decimal** for weights or volumes.
- **Categories** (Products > Categories): enter a category name.
- **Parties** (Parties): add a name, phone and party type: **Customer** or **Supplier**.

<!-- ![Parties](images/03-parties.png) -->

## 4. Products

1. Open **Products** and add a new product.
2. Enter the name, supplier, category, base unit, cost price, selling price and minimum and maximum stock.
3. Optionally set a secondary unit and an image, then save.

Stock is added by recording a purchase.

**Searching:** type a product name or supplier in the search box, or filter by category.

<!-- ![Products](images/04-products.png) -->

## 5. Purchases

1. Open **Purchases** and choose **New Purchase**.
2. Select the supplier and add the items.
3. Enter the paid amount and payment type. The due amount is calculated.
4. Confirm. Stock increases and a payment record is created.

<!-- ![Purchase](images/05-purchase.png) -->

## 6. Sales

1. Open **Sales** and choose **Create Sale**.
2. Select a customer, or type a new customer name.
3. Add products and quantities, choose the payment mode and save.
4. Stock decreases. A sale larger than the available stock is rejected.

In the sales list you can view, filter by customer or date, export to Excel, or delete a sale. Deleting a sale returns its items to stock.

<!-- ![Sale](images/06-sale.png) -->

## 7. Returns

**Customer return (credit note):** open the sale, press **Return / Credit Note**, enter the return quantities and reason, then submit. Stock increases.

**Supplier return (debit note):** open the purchase, press **Return / Debit Note** and do the same. Stock decreases.

You cannot return more than the original quantity, including earlier returns.

<!-- ![Return](images/07-return.png) -->

## 8. Damaged stock and adjustments

- **Damaged stock** (Products > Damaged Stock): choose the product, quantity and reason, then press **Mark as Damaged**.
- **Stock adjustment** (Products > Stock Adjustment): choose the product, enter the correct new quantity and a reason, then confirm. Use this when the physical count differs from the system.

Stock can never become negative.

<!-- ![Stock](images/08-stock.png) -->

## 9. Payments and activity

- **Payments:** view credit and debit transactions, filter by party or date, and export to Excel.
- **Activity:** review recorded actions and filter them by date or type.

<!-- ![Payments](images/09-payments.png) -->

## 10. Reports

| Report | Shows |
|---|---|
| Current Stock | Quantities and stock value |
| Low Stock | Products at or below their limit, or out of stock |
| Sales Summary | Sales for a date range, with Excel export |
| Profit & Loss | Sales compared with purchases |
| Customer Outstanding | Billed, collected and remaining amounts |

<!-- ![Reports](images/10-reports.png) -->

## 11. Administration

- **Create User:** enter the user details, choose a role and set a password of at least 8 characters.
- **Users:** search, edit, delete or pause accounts, and manage roles.
- **Permissions:** select a user, set what they can view, create, update or delete, then press **Save Permissions**. **Reset to Default** restores the role's defaults.
- **Password requests** (top bar): approve or decline password changes and resume held accounts.

<!-- ![Users](images/11-users.png) -->

## 12. Your profile

Open your profile to update your name, email, phone and photo. To change your password, use **Request Password Change** and wait for approval if asked.

