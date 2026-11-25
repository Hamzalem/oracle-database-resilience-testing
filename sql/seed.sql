
INSERT INTO WAREHOUSES (warehouse_name, city, capacity)
VALUES ('Entrepot Marrakech', 'Marrakech', 1000);

INSERT INTO WAREHOUSES (warehouse_name, city, capacity)
VALUES ('Entrepot Casablanca', 'Casablanca', 2000);

INSERT INTO WAREHOUSES (warehouse_name, city, capacity)
VALUES ('Entrepot Rabat', 'Rabat', 1500);

INSERT INTO INVENTORY
(warehouse_id, product_name, quantity, unit_price)
VALUES (1, 'Ordinateur HP', 50, 6500);

INSERT INTO INVENTORY
(warehouse_id, product_name, quantity, unit_price)
VALUES (2, 'Imprimante Canon', 30, 1800);

INSERT INTO INVENTORY
(warehouse_id, product_name, quantity, unit_price)
VALUES (3, 'Ecran Samsung', 25, 2200);

COMMIT;
