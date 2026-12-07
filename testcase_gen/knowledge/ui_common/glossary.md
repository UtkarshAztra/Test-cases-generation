# Glossary — Aurora

These are the domain terms and abbreviations a tester will see on screen. Terms are written as they appear (upper case where the screen shows upper case). Meanings are plain English.

Page names used below: Login, Home, Planner Home, Merchandising, Demand Workspace, Cold Start, Supply Protection, Supply Planning, S&OP Command, Orders, Returns.

## General retail and planning terms

| Term as shown on screen | Meaning | Pages where it appears |
|---|---|---|
| SKU | Stock keeping unit. One sellable item, for example one style in one colour and size. | Most pages |
| STYLE | A product design. In fashion, one style can have many SKUs (colours and sizes). | Returns, Home |
| Dept / DEPT / Department | Department. A level in the product hierarchy, for example "Knits". | Planner Home, Demand Workspace, Returns |
| DIV / Division | Division. A level above department in the product hierarchy. | Demand Workspace, Planner Home, Supply Planning |
| Subclass / SubCl | A level below department in the product hierarchy. | Planner Home, Demand Workspace |
| Cluster | A group of stores or products that are planned together. | Supply Planning |
| DC | Distribution centre. A warehouse that supplies stores and online orders. | Supply Protection, Supply Planning, Returns |
| All DCs | Shows data for every distribution centre together. | Supply Protection |
| FC | Fulfilment centre. A warehouse that ships online orders to customers. | Docs only on Supply Protection (old design) |
| Vendor | An outside supplier that makes or sells goods to the business. | Supply Protection, Supply Planning |
| Vendor Orders / Distribution Orders | Orders to an outside supplier, or stock transfers between the company's own sites. Distribution is not yet available. | Supply Planning |
| Vendor / Distribution (switch) | The supply source. Vendor means buying from a supplier. Distribution means moving stock internally and is disabled ("coming soon"). | Supply Protection |
| PO | Purchase order. A firm order placed with a vendor. | Supply Planning, S&OP Command, Supply Protection (approve result) |
| Open POs | Purchase orders that have not been fully received yet. | S&OP Command |
| D2C | Direct to consumer. Sales through the company's own website or app. | Demand Workspace, Cold Start, Returns, Planner Home |
| Omni / Omnichannel | Selling across stores and online together. | Demand Workspace, Cold Start, Returns |
| BOPIS | Buy online, pick up in store. | Docs only (old Supply Protection design) |
| SFS | Ship from store. An online order sent from a store instead of a warehouse. | Docs only (old Supply Protection design) |
| BORIS | Buy online, return in store. | Returns |
| Wxx (for example W14, W29) | Week number in the planning calendar. | Home, Planner Home, Demand Workspace, Returns |
| 4W / 7D | Last 4 weeks / last (or next) 7 days. | Returns, Home |
| SS25 / Q2 | A season (for example Spring-Summer 2025) or a quarter. | S&OP Command |
| On Hand / ON HAND | Units physically in stock now. | Planner Home, Supply Protection |
| ON ORDER | Units already ordered from vendors but not yet received. | Supply Protection |
| Days Cover / DAYS COVER / days of cover | How many days the current stock will last at the expected selling rate. "Unknown" means the system has no figure for that item. | Supply Protection, Home |
| WoS / WOS / AVG WOS | Weeks of supply. How many weeks the current stock will last. "AVG" means average across the items shown. | Planner Home, Home, Supply Planning |
| WOS tgt | Target weeks of supply set by the stock policy. | Supply Planning |
| Safety stock / SS | Extra stock kept to protect against higher demand or late deliveries. | Supply Protection, Supply Planning, S&OP Command |
| SS (Z*) | Safety stock in units, with the service factor used to calculate it shown as a small "Z" number next to it. Red means stock on hand is below safety stock. | Supply Protection |
| Z* | Service factor. A number that sets how much safety stock to hold. A higher number means more protection against running out. | Supply Protection, Supply Planning |
| Service Level | Share of customer demand the business can fill from stock, as a percentage. | Supply Protection, Home, S&OP Command |
| Stockout / Stockouts 7D | Running out of stock. "Stockouts 7D" counts items out of stock within 7 days. | Home, S&OP Command |
| Stockout Risk | Items likely to run out soon. | S&OP Command |
| Revenue at Risk / REV AT RISK / Rev Risk | Sales money the business may lose if no action is taken, shown as an amount. There is no fixed format; tests check only that an amount is shown. | Supply Protection, Home, S&OP Command |
| SKUs at Risk | Number of items that need action in the current window. | Supply Protection |
| REC QTY | Recommended quantity. The order quantity the system suggests. "—" means no order is suggested. | Supply Protection |
| OVERRIDE | A quantity the planner types to replace the system's recommendation. | Supply Protection, Demand Workspace |
| reason (optional) | A short note explaining why the planner changed a row. | Supply Protection |
| IGNORE | Tick box to dismiss a recommendation. The row turns grey and is not approved. | Supply Protection |
| Approve (N) | Approves all pending, not-ignored rows. N is how many rows will be approved. | Supply Protection |
| Save (N) | Saves the rows the planner has changed. N is how many rows have unsaved changes. | Supply Protection |
| critical / warning / monitor | Risk levels. Critical means 7 days of cover or less (red). Warning means about 8 to 14 days (amber). Monitor means more than 14 days. | Supply Protection, Planner Home, S&OP Command |
| MOQ | Minimum order quantity. The smallest order a vendor will accept. | Supply Planning |
| Lumping | Combining or delaying small orders so they reach the vendor's minimum. | Supply Planning |
| Lead time | Days between placing an order and receiving the goods. | Supply Planning |
| OTIF / Vendor OTIF / OTIF (12m) | On time in full. Share of vendor deliveries that arrived on time and complete. "12m" means over the last 12 months. | Supply Planning, S&OP Command |
| ATP / ATP Coverage | Available to promise. Stock that can still be promised to customers. Coverage compares that stock to demand. | Orders, S&OP Command |
| OTB / OTB Utilisation | Open to buy. The purchase budget still available for the season. Utilisation is the share already used. | Home, S&OP Command |
| Working Capital / WC | Money tied up in stock. | S&OP Command, Supply Planning |
| Disposition | What happens to a returned item, for example restock or write-off. | Returns, S&OP Command |
| Restock (A-grade) | A returned item good enough to sell again as new. | Returns |
| Write-off | A returned item that cannot be sold and is written off. | Returns |
| Ship-back | A returned item sent back to the warehouse. | Returns |

## Planning horizon and windows

| Term as shown on screen | Meaning | Pages where it appears |
|---|---|---|
| frozen | The nearest weeks. Orders are fixed and cannot change. | Supply Protection (ZONE column) |
| slushy | The middle weeks. Orders are placed but can still be adjusted within limits agreed with the vendor. | Supply Protection (ZONE column, Flex window) |
| liquid | The furthest weeks. Nothing is committed yet, so new orders can be planned freely. | Supply Protection (ZONE column) |
| Fence / "new orders at fence" | The point where the slushy zone ends and the liquid zone starts. New orders are planned from here. | Supply Protection |
| Plan window | View of new orders the system recommends placing at the fence. | Supply Protection |
| Flex window | View of changes to orders already placed with vendors, still in the slushy zone. | Supply Protection |
| Plan Orders | Number of new vendor-to-DC orders recommended in the Plan window. | Supply Protection |
| Flex / Flex Triggers | A suggested change to an already committed order. Flex Triggers counts these suggestions. | Supply Protection, Supply Planning |
| Auto-applied / auto-applied | A flex change small enough (within the vendor's agreed limit) to be applied without negotiation. | Supply Protection |
| Escalations / escalated | A flex change larger than the vendor's limit. It needs manual review or negotiation with the vendor. | Supply Protection, Supply Planning |
| blocked | A flex change that cannot be applied. | Supply Protection |
| DRIVER | The reason a flex change was suggested, for example "promo" or "event". | Supply Protection |
| DEVIATION | How far current demand differs from the forecast, in percent. The small "±N%" is the vendor's allowed limit. | Supply Protection |
| Q ORIGINAL | Quantity on the order as first placed. | Supply Protection |
| FLEX Δ | The suggested change in units (plus or minus). | Supply Protection |
| REVISED | The new order quantity: original quantity plus the flex change. | Supply Protection |
| OUTCOME | Result of the flex check: auto-applied, escalated or blocked. | Supply Protection |
| Horizon (Short / Mid / Long, In-Szn / Pre-Szn / LR) | How far ahead the plan looks, for example 4, 8 or 13 weeks. Names depend on the business setup. | Planner Home, Demand Workspace |

## Forecasting and demand terms

| Term as shown on screen | Meaning | Pages where it appears |
|---|---|---|
| Forecast / Base Forecast | The expected future sales. "Base" means before any planner or team adjustments. | Planner Home, Demand Workspace, Cold Start |
| Plan / Plan Variance | The agreed sales plan, and how far actual sales differ from it in percent. | Planner Home |
| Bias / AVG Bias | Whether the forecast is usually too high or too low. | Home, Planner Home, S&OP Command |
| WMAPE / Forecast Accuracy | Measures of how close the forecast was to actual sales. | Home |
| Ensemble Conf / Avg Conf / Conf. | How confident the forecasting models are in the forecast. | Planner Home, Home |
| Uplift / Uplift % | Extra demand expected from an event, promotion or weather. | Planner Home, Demand Workspace |
| Baseline | Normal expected demand without special events. | Planner Home, Cold Start |
| Demand sensing / Sensing | Adjusting the near-term forecast using very recent signals such as sales, weather or social trends. | Demand Workspace |
| Elasticity | How much demand changes when the price changes. | Demand Workspace |
| Mechanic | Type of promotion, for example buy-one-get-one. | Demand Workspace |
| Lens (Demand / Sales / Category / Consensus) | A team's view of the forecast. Each team adjusts and approves its own lens. | Demand Workspace |
| Dem / Sal / Cat / Ove | Short labels for Demand, Sales, Category and Override changes. | Demand Workspace |
| Consensus / Consensus Demand | The final forecast all teams agree on. | Demand Workspace, S&OP Command |
| Δ | Change or difference, for example versus the base forecast. | Demand Workspace, Supply Protection |
| Σ UNITS | Total units across all weeks shown. | Demand Workspace |
| Cold start | Forecasting a new item that has no sales history, using similar existing items. | Cold Start, Home |
| Comparison items | Existing items used to forecast a new item. | Cold Start |
| Pre-launch / In-life (NP-1 / NP-2) | A new item before it goes on sale / in its first weeks of selling. | Cold Start |
| P10 / P90 / p10–p90 band | Low and high forecast estimates. The real result should fall between them most of the time. | Cold Start |
| P50 | The middle forecast estimate. | Supply Planning |
| Composite Confidence (High / Moderate / Low) | Overall confidence in a new-item forecast. | Cold Start |
| graduating | A new item that has enough sales history to move to the normal forecast. | Cold Start |
| diverged | A new item whose actual sales differ a lot from its comparison items. | Cold Start |
| F_unc | Unconstrained forecast. Demand if supply had no limits. | Supply Planning |
| F_c / Constrained | Constrained forecast. The demand the business can actually supply. | Supply Planning, S&OP Command |
| Gap / Constrained Gap | The difference between unconstrained and constrained forecast, in units. | Supply Planning |
| Shaping / Demand Shaping | Actions to move demand to match supply, for example better visibility, marketing, offering a substitute or a price change. | Supply Planning |
| Lever / Lever Insufficient | A shaping action. "Insufficient" means the action cannot close the full gap. | Supply Planning |
| Demand-shift | Demand that grew after orders were frozen. | Supply Planning |

## Process and system terms

| Term as shown on screen | Meaning | Pages where it appears |
|---|---|---|
| S&OP | Sales and operations planning. A regular meeting cycle where demand, supply and finance agree one plan. | S&OP Command, Login, Home |
| Demand Review / Supply Review / Financial Recon / Pre-S&OP / Executive S&OP | The five steps of the S&OP cycle, from forecast review to final executive approval. | S&OP Command |
| Meeting Mode | A presentation view for running the S&OP meeting. | S&OP Command |
| Agent / Agent Alerts / Agent Decision Workflows | Automated helpers in Aurora that watch data and raise alerts or suggestions for planners. | Home, Planner Home, S&OP Command |
| Execution gap / Structural gap | Types of agent alert. Roughly, a short-term problem versus a problem in the plan itself. | Planner Home |
| Priority Queue | List of the most urgent items needing attention. | Home |
| Exception Queue | List of orders with problems, for example likely to be late. | Orders |
| At-Risk / On-Time Rate / Revenue Pipeline | Orders likely to be late; share of orders on time; total value of open orders. | Orders |
| SSO | Single sign-on. Signing in with a company account instead of a separate Aurora password. Shown as "Continue with SSO" only when switched on. | Login |
| Workspace admin | The person in the customer's company who creates Aurora accounts. | Login |
