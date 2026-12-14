-- Datos de ejemplo: los mismos dos negocios que el frontend en modo demo.
INSERT INTO tenants (id, name) VALUES
  ('la-esquina', 'Bar La Esquina'),
  ('burger-norte', 'Burger Norte');

INSERT INTO order_counters (tenant_id) VALUES ('la-esquina'), ('burger-norte');

INSERT INTO dining_tables (tenant_id, name, position)
SELECT 'la-esquina', n, row_number() OVER ()
FROM unnest(ARRAY['Barra','Mesa 1','Mesa 2','Mesa 3','Mesa 4','Mesa 5','Mesa 6','Terraza 1','Terraza 2']) AS n;

INSERT INTO dining_tables (tenant_id, name, position)
SELECT 'burger-norte', n, row_number() OVER ()
FROM unnest(ARRAY['Para llevar','Mesa 1','Mesa 2','Mesa 3','Mesa 4']) AS n;

INSERT INTO menu_categories (tenant_id, id, name, station, position) VALUES
  ('la-esquina','entrantes','Entrantes','kitchen',1),
  ('la-esquina','principales','Principales','kitchen',2),
  ('la-esquina','bebidas','Bebidas','bar',3),
  ('la-esquina','cafes','Cafés e infusiones','bar',4),
  ('la-esquina','copas','Copas y combinados','bar',5),
  ('la-esquina','postres','Postres','kitchen',6),
  ('burger-norte','entrantes','Para picar','kitchen',1),
  ('burger-norte','principales','Hamburguesas y bocadillos','kitchen',2),
  ('burger-norte','menus','Menús','kitchen',3),
  ('burger-norte','bebidas','Bebidas','bar',4),
  ('burger-norte','postres','Postres','kitchen',5);

INSERT INTO menu_items (tenant_id, id, name, price_cents, category, position) VALUES
  ('la-esquina','croquetas','Croquetas de jamón',950,'entrantes',1),
  ('la-esquina','bravas','Patatas bravas',650,'entrantes',2),
  ('la-esquina','tomate','Ensalada de tomate',800,'entrantes',3),
  ('la-esquina','ensaladilla','Ensaladilla rusa',750,'entrantes',4),
  ('la-esquina','padron','Pimientos de Padrón',800,'entrantes',5),
  ('la-esquina','calamares','Calamares a la romana',1200,'entrantes',6),
  ('la-esquina','gambas','Gambas al ajillo',1400,'entrantes',7),
  ('la-esquina','pulpo','Pulpo a la gallega',1650,'entrantes',8),
  ('la-esquina','jamon','Jamón ibérico',1800,'entrantes',9),
  ('la-esquina','queso','Tabla de quesos',1100,'entrantes',10),
  ('la-esquina','huevos','Huevos rotos con jamón',1250,'entrantes',11),
  ('la-esquina','pan','Pan con tomate',350,'entrantes',12),
  ('la-esquina','hamburguesa','Hamburguesa de ternera',1350,'principales',13),
  ('la-esquina','bacalao','Bacalao a la brasa',1800,'principales',14),
  ('la-esquina','tortilla','Tortilla de patata',900,'principales',15),
  ('la-esquina','entrecot','Entrecot de ternera',2200,'principales',16),
  ('la-esquina','secreto','Secreto ibérico',1650,'principales',17),
  ('la-esquina','merluza','Merluza a la plancha',1700,'principales',18),
  ('la-esquina','paella','Paella de marisco',1600,'principales',19),
  ('la-esquina','carbonara','Espaguetis carbonara',1150,'principales',20),
  ('la-esquina','bocata','Bocadillo de calamares',900,'principales',21),
  ('la-esquina','menu','Menú del día (con bebida)',1450,'principales',22),
  ('la-esquina','cana','Caña',250,'bebidas',23),
  ('la-esquina','refresco','Refresco',280,'bebidas',24),
  ('la-esquina','vino','Copa de vino',320,'bebidas',25),
  ('la-esquina','agua','Agua',200,'bebidas',26),
  ('la-esquina','doble','Doble de cerveza',330,'bebidas',27),
  ('la-esquina','sinalcohol','Cerveza sin alcohol',260,'bebidas',28),
  ('la-esquina','tintoverano','Tinto de verano',300,'bebidas',29),
  ('la-esquina','vermut','Vermut',350,'bebidas',30),
  ('la-esquina','cafe','Café solo',150,'bebidas',31),
  ('la-esquina','cafeleche','Café con leche',170,'bebidas',32),
  ('la-esquina','infusion','Infusión',180,'bebidas',33),
  ('la-esquina','zumo','Zumo de naranja',300,'bebidas',34),
  ('la-esquina','gintonic','Gin-tonic',800,'bebidas',35),
  ('la-esquina','copa','Copa combinada',750,'bebidas',36),
  ('la-esquina','botella','Botella de vino de la casa',1800,'bebidas',37),
  ('la-esquina','vinollevar','Botella de vino (para llevar)',1400,'bebidas',38),
  ('la-esquina','latallevar','Refresco en lata (para llevar)',200,'bebidas',39),
  ('la-esquina','tarta','Tarta de queso',550,'postres',40),
  ('la-esquina','flan','Flan casero',450,'postres',41),
  ('la-esquina','torrija','Torrija caramelizada',500,'postres',42),
  ('la-esquina','arroz','Arroz con leche',450,'postres',43),
  ('la-esquina','helado','Helado artesano',450,'postres',44),
  ('la-esquina','coulant','Coulant de chocolate',650,'postres',45),
  ('la-esquina','fruta','Fruta del tiempo',400,'postres',46),
  ('burger-norte','aros','Aros de cebolla',390,'entrantes',1),
  ('burger-norte','nuggets','Nuggets (6)',450,'entrantes',2),
  ('burger-norte','patatas','Patatas fritas',300,'entrantes',3),
  ('burger-norte','deluxe','Patatas deluxe con salsa',450,'entrantes',4),
  ('burger-norte','alitas','Alitas de pollo (8)',590,'entrantes',5),
  ('burger-norte','fingers','Fingers de queso (5)',520,'entrantes',6),
  ('burger-norte','nachos','Nachos con queso y guacamole',690,'entrantes',7),
  ('burger-norte','ensalada','Ensalada del huerto',650,'entrantes',8),
  ('burger-norte','clasica','Menú clásico',890,'principales',9),
  ('burger-norte','doble','Doble queso',1090,'principales',10),
  ('burger-norte','pollo','Pollo crujiente',950,'principales',11),
  ('burger-norte','bacon','Bacon cheese',1050,'principales',12),
  ('burger-norte','bbq','Burger BBQ',1150,'principales',13),
  ('burger-norte','veggie','Veggie de garbanzos',980,'principales',14),
  ('burger-norte','smash','Smash burger',1190,'principales',15),
  ('burger-norte','picante','Burger picante',1090,'principales',16),
  ('burger-norte','hotdog','Hot dog',650,'principales',17),
  ('burger-norte','wrap','Wrap de pollo',790,'principales',18),
  ('burger-norte','infantil','Menú infantil',690,'principales',19),
  ('burger-norte','menudoble','Menú doble queso',1290,'principales',20),
  ('burger-norte','cola','Cola',250,'bebidas',21),
  ('burger-norte','batido','Batido',390,'bebidas',22),
  ('burger-norte','colazero','Cola zero',250,'bebidas',23),
  ('burger-norte','naranja','Refresco de naranja',250,'bebidas',24),
  ('burger-norte','agua','Agua',180,'bebidas',25),
  ('burger-norte','cerveza','Cerveza',300,'bebidas',26),
  ('burger-norte','cervezasin','Cerveza sin alcohol',300,'bebidas',27),
  ('burger-norte','te','Té helado',270,'bebidas',28),
  ('burger-norte','limonada','Limonada',320,'bebidas',29),
  ('burger-norte','cafe','Café',150,'bebidas',30),
  ('burger-norte','lata','Refresco en lata (para llevar)',220,'bebidas',31),
  ('burger-norte','cervezallevar','Cerveza (para llevar)',280,'bebidas',32),
  ('burger-norte','helado','Helado',320,'postres',33),
  ('burger-norte','brownie','Brownie',360,'postres',34),
  ('burger-norte','tarta','Tarta de queso',450,'postres',35),
  ('burger-norte','cookie','Cookie de chocolate',280,'postres',36),
  ('burger-norte','sundae','Sundae de fresa',420,'postres',37),
  ('burger-norte','donut','Donut glaseado',300,'postres',38);

-- Categorías propias de cada local: cafés y copas en La Esquina, menús en Burger Norte.
UPDATE menu_items SET category = 'cafes' WHERE tenant_id = 'la-esquina' AND id IN ('cafe','cafeleche','infusion');
UPDATE menu_items SET category = 'copas' WHERE tenant_id = 'la-esquina' AND id IN ('gintonic','copa');
UPDATE menu_items SET category = 'menus' WHERE tenant_id = 'burger-norte' AND id IN ('clasica','infantil','menudoble');

-- Las bebidas se preparan en barra; el resto, en cocina.
UPDATE menu_items SET station = 'bar' WHERE category IN ('bebidas', 'cafes', 'copas');

-- IVA: 10 % por defecto (comida y bebida servidas en el local, incluido el alcohol);
-- 21 % para lo que se vende para llevar sin servicio (refrescos azucarados y alcohol).
UPDATE menu_items SET vat_percent = 21 WHERE id IN ('vinollevar', 'latallevar', 'lata', 'cervezallevar');
