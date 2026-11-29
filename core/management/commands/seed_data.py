from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta, date
from accounts.models import User
from listings.models import Category, Item, ItemImage, SavedItem
from communities.models import Community, CommunityMembership, CommunityAnnouncement
from borrowing.models import BorrowRequest, HandoverVerification, BorrowPassport
from reviews.models import Review
from notifications.models import Notification


class Command(BaseCommand):
    help = "Seeds the database with 10+ users, 8 categories, 4 communities, 20+ items, and transactions."

    def handle(self, *args, **options):
        self.stdout.write("Starting BorrowBuddy database seeding...")

        # 1. Categories
        cat_data = [
            ("Electronics", "electronics", "laptop", "Laptops, monitors, chargers, adapters, and gadgets.", 1),
            ("Books & Education", "books-education", "book-open", "Textbooks, reference guides, calculators, and study kits.", 2),
            ("Tools & Equipment", "tools-equipment", "wrench", "Power drills, toolkits, multimeters, and soldering irons.", 3),
            ("Sports & Fitness", "sports-fitness", "dumbbell", "Badminton rackets, dumbbells, yoga mats, and cricket sets.", 4),
            ("Photography", "photography", "camera", "DSLRs, mirrorless cameras, prime lenses, tripods, and gimbals.", 5),
            ("Home Essentials", "home-essentials", "home", "Steam irons, induction cookers, vacuum cleaners, and heaters.", 6),
            ("Event Accessories", "event-accessories", "sparkles", "Projectors, party speakers, fairy lights, and portable screens.", 7),
            ("Other", "other", "package", "Miscellaneous useful equipment, board games, and musical gear.", 8),
        ]
        categories = {}
        for name, slug, icon, desc, order in cat_data:
            cat, _ = Category.objects.get_or_create(
                slug=slug,
                defaults={'name': name, 'icon': icon, 'description': desc, 'order': order}
            )
            categories[slug] = cat

        # 2. Users
        users_data = [
            ("aryan", "Aryan", "Sharma", "aryan@college.edu", "BH-4, Room 312, LPU Campus", 96),
            ("sneha", "Sneha", "Verma", "sneha@college.edu", "GH-2, Block B, LPU Campus", 94),
            ("rohan", "Rohan", "Mehta", "rohan@college.edu", "Law Gate, Near Main Market", 92),
            ("kartik", "Kartik", "Singh", "kartik@college.edu", "BH-2, Room 108, LPU Campus", 95),
            ("diya", "Diya", "Kapoor", "diya@college.edu", "Block 34, Polytechnic Wing", 98),
            ("ananya", "Ananya", "Roy", "ananya@college.edu", "Girls Hostel 3, Room 405", 91),
            ("vikram", "Vikram", "Patel", "vikram@college.edu", "Mechanical Workshops, Block 36", 89),
            ("meera", "Meera", "Nair", "meera@college.edu", "Block 28, Science Complex", 93),
            ("kabir", "Kabir", "Joshi", "kabir@college.edu", "GT Road Scholars PG", 90),
            ("summit", "Summit", "Kumar", "summit@borrowbuddy.in", "Central Campus, LPU", 97),
        ]
        users = {}
        for username, fname, lname, email, loc, trust in users_data:
            u = User.objects.filter(username=username).first()
            if not u:
                u = User.objects.create_user(
                    username=username,
                    email=email,
                    password="borrowbuddy123",
                    first_name=fname,
                    last_name=lname,
                    general_location=loc,
                    trust_score=trust,
                    is_email_verified=True,
                    is_phone_verified=True
                )
            users[username] = u

        # Superuser / Admin
        admin_user = User.objects.filter(username='admin').first()
        if not admin_user:
            admin_user = User.objects.create_superuser(
                username='admin',
                email='admin@borrowbuddy.com',
                password='adminpassword123',
                first_name='Admin',
                last_name='BorrowBuddy',
                trust_score=100
            )
        users['admin'] = admin_user

        # 3. Communities
        comm_data = [
            ("College Community", "college-community", "college", "LPU Campus, Phagwara", "The central campus sharing network for students, researchers, and faculty."),
            ("Hostel Community", "hostel-community", "hostel", "BH & GH Residence Blocks", "Dormitory and hostel peer network for quick room-to-room borrowing of daily essentials."),
            ("Apartment Circle", "apartment-circle", "apartment", "Law Gate Apartments", "Off-campus residential society sharing tools, appliances, and sports gear."),
            ("Local Neighbourhood", "local-neighbourhood", "neighborhood", "Phagwara Central", "Local community circle connecting trusted neighbourhood families and professionals."),
        ]
        communities = {}
        for name, slug, ctype, loc, desc in comm_data:
            comm, _ = Community.objects.get_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'community_type': ctype,
                    'location': loc,
                    'description': desc,
                    'creator': users['aryan']
                }
            )
            # Add all users as members
            for u in users.values():
                CommunityMembership.objects.get_or_create(community=comm, user=u, defaults={'role': 'member'})
            communities[slug] = comm

        # 4. 20+ Sample Items (with real photographs & matching prompt/mockup specs)
        items_seed = [
            ("MacBook Air M1 (16GB RAM)", "electronics", "aryan", 150.00, 2.1, "like_new",
             "Apple MacBook Air with M1 chip, 16GB unified memory, 512GB SSD. Perfect for coding, video editing, or design presentations.",
             "https://images.unsplash.com/photo-1517336714731-489689fd1ca8?auto=format&fit=crop&w=800&q=80", True),
            
            ("Competitive Exam Textbooks & GATE Prep Kit", "books-education", "sneha", 50.00, 1.3, "good",
             "Complete Made Easy & Ace Academy GATE CSE engineering notes, previous years solved questions, and algorithms textbook.",
             "https://images.unsplash.com/photo-1497633762265-9d179a990aa6?auto=format&fit=crop&w=800&q=80", True),

            ("Bosch Professional Cordless Drill (12V)", "tools-equipment", "rohan", 100.00, 3.0, "like_new",
             "Cordless drill/driver kit with 2 lithium-ion batteries, fast charger, and 30-piece drill and screwdriver bit set.",
             "https://images.unsplash.com/photo-1504148455328-c376907d081c?auto=format&fit=crop&w=800&q=80", True),

            ("Canon EOS 200D DSLR Camera with 18-55mm STM Lens", "photography", "kartik", 200.00, 1.8, "like_new",
             "24.2 MP APS-C sensor, Dual Pixel CMOS AF, Full HD 60fps video, Vari-angle touchscreen. Includes 64GB SanDisk card, 2 batteries, and carry bag.",
             "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=800&q=80", True),

            ("Yonex Carbon Pro Badminton Set with Shuttles", "sports-fitness", "diya", 30.00, 2.5, "good",
             "Pair of Yonex Nanoray lightweight carbon fiber rackets with Yonex Mavis 350 nylon shuttles. Ready to play on campus courts.",
             "https://images.unsplash.com/photo-1626224583764-f87db24ac4ea?auto=format&fit=crop&w=800&q=80", True),

            ("Casio FX-991EX ClassWiz Scientific Calculator", "books-education", "ananya", 0.00, 0.8, "good",
             "552 functions advanced scientific calculator. Permitted in university end-term examinations. Free community sharing!",
             "https://images.unsplash.com/photo-1594980596870-8aa52a78d8cd?auto=format&fit=crop&w=800&q=80", False),

            ("Sony WH-1000XM4 Noise Cancelling Headphones", "electronics", "vikram", 80.00, 1.5, "like_new",
             "Industry-leading active noise cancelling headphones with 30-hour battery life. Perfect for deep focus study sessions.",
             "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=800&q=80", True),

            ("Hero Sprint 21-Speed Mountain Bicycle", "sports-fitness", "kabir", 100.00, 1.5, "good",
             "21-speed Shimano gear mountain cycle with front suspension and dual disc brakes. Includes sturdy combination lock and helmet.",
             "https://images.unsplash.com/photo-1485965120184-e220f721d03e?auto=format&fit=crop&w=800&q=80", True),

            ("Yamaha F310 Acoustic Guitar with Gig Bag", "other", "summit", 70.00, 2.0, "like_new",
             "Full-size spruce top acoustic guitar with rich resonant tone. Fresh D'Addario strings, electronic clip-on tuner, and plectrums included.",
             "https://images.unsplash.com/photo-1510915361894-db8b60106cb1?auto=format&fit=crop&w=800&q=80", False),

            ("Quechua 3-Person Waterproof Camping Tent", "sports-fitness", "aryan", 120.00, 2.2, "like_new",
             "Quick-pitch dome tent with waterproof rainfly and groundsheet. Excellent for weekend trips to Himachal or camping treks.",
             "https://images.unsplash.com/photo-1504280390367-361c6d9f38f4?auto=format&fit=crop&w=800&q=80", False),

            ("DJI Osmo Mobile 6 Smartphone Gimbal", "photography", "sneha", 90.00, 1.2, "like_new",
             "3-axis handheld smartphone stabilizer with ActiveTrack 5.0 and built-in extension rod. Cinematic footage for reels and vlogs.",
             "https://images.unsplash.com/photo-1544716278-ca5e3f4abd8c?auto=format&fit=crop&w=800&q=80", False),

            ("Anker Nebula Capsule Mini Portable Projector", "event-accessories", "rohan", 160.00, 3.1, "like_new",
             "Soda-can size DLP smart projector with 360-degree speaker and Android TV. Stream movies anywhere up to 100 inches.",
             "https://images.unsplash.com/photo-1517604931442-7e0c8ed2963c?auto=format&fit=crop&w=800&q=80", False),

            ("Stanley Hand Toolkit with Hammer & Screwdrivers", "tools-equipment", "kartik", 0.00, 1.7, "good",
             "Comprehensive 65-piece household repair tool set with claw hammer, tape measure, pliers, and hex keys. Free community loan.",
             "https://images.unsplash.com/photo-1581147036324-c17ac41dfa6c?auto=format&fit=crop&w=800&q=80", False),

            ("Philips Heavy-Duty Steam Iron & Board", "home-essentials", "diya", 40.00, 2.4, "good",
             "2000W steam iron with ceramic non-stick soleplate and folding tabletop ironing board.",
             "https://images.unsplash.com/photo-1583847268964-b28dc8f51f92?auto=format&fit=crop&w=800&q=80", False),

            ("Prestige 2000W Induction Cooktop with Pan", "home-essentials", "ananya", 50.00, 0.9, "good",
             "Portable induction cooktop with Indian menu preset buttons. Includes induction-compatible stainless steel saucepan.",
             "https://images.unsplash.com/photo-1556911220-e15b29be8c8f?auto=format&fit=crop&w=800&q=80", False),

            ("JBL PartyBox Portable Bluetooth Speaker", "event-accessories", "vikram", 150.00, 1.6, "like_new",
             "Powerful 100W party speaker with dynamic synced light show, wireless mic input, and 12-hour rechargeable battery.",
             "https://images.unsplash.com/photo-1545454675-3531b543be5d?auto=format&fit=crop&w=800&q=80", False),

            ("Adjustable Dumbbells Set (2.5kg to 25kg)", "sports-fitness", "meera", 60.00, 1.4, "good",
             "Solid cast-iron adjustable weight plates with knurled spinlock bars for strength training.",
             "https://images.unsplash.com/photo-1584735935682-2f2b69dff9d2?auto=format&fit=crop&w=800&q=80", False),

            ("Catan & Codenames Board Games Combo", "other", "kabir", 40.00, 1.6, "good",
             "Classic Settlers of Catan strategy board game and Codenames word game. Complete with all wooden tokens, cards, and dice.",
             "https://images.unsplash.com/photo-1610890716171-6b1bb98ffd09?auto=format&fit=crop&w=800&q=80", False),

            ("Sigma 30mm f/1.4 DC DN Contemporary Lens", "photography", "summit", 120.00, 2.1, "like_new",
             "Fast prime portrait lens for Sony E-mount. Beautiful bokeh and crisp low-light clarity.",
             "https://images.unsplash.com/photo-1617005082133-548c4dd27f35?auto=format&fit=crop&w=800&q=80", False),

            ("Ring Light with 6ft Tripod and Phone Mount", "photography", "aryan", 40.00, 2.1, "good",
             "12-inch dimmable LED ring light with 3 color temperature modes. Ideal for interviews, online presentations, and shoots.",
             "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=800&q=80", False),
        ]

        created_items = []
        for title, cat_slug, owner_uname, price, dist, cond, desc, fallback_img, is_feat in items_seed:
            owner = users[owner_uname]
            cat = categories[cat_slug]
            is_free = (price == 0.00)
            
            item, created = Item.objects.get_or_create(
                title=title,
                defaults={
                    'owner': owner,
                    'category': cat,
                    'community': communities['college-community'],
                    'daily_price': price,
                    'is_free': is_free,
                    'distance_km': dist,
                    'condition': cond,
                    'description': desc,
                    'location_name': owner.general_location,
                    'is_featured': is_feat,
                    'is_available': True,
                    'rules': "Handle with utmost peer care. Return clean and on-time.",
                    'pickup_instructions': "Meet at Central Library entrance or message via chat to arrange handover.",
                    'views_count': 14 + int(dist * 10)
                }
            )
            created_items.append(item)

            # Create default passport entry
            BorrowPassport.objects.get_or_create(
                item=item,
                event_type='registered',
                defaults={
                    'title': "Registered on BorrowBuddy",
                    'description': f"Listed in {item.get_condition_display()} condition by {owner.display_name}.",
                    'condition_at_event': item.condition
                }
            )

        # 5. Sample Borrow Transactions & Reviews
        item_laptop = created_items[0]
        item_books = created_items[1]
        item_drill = created_items[2]
        item_camera = created_items[3]
        item_badminton = created_items[4]

        today = date.today()

        # Transaction 1: Completed Return & Review (Laptop borrowed by sneha from aryan)
        br1, _ = BorrowRequest.objects.get_or_create(
            item=item_laptop,
            borrower=users['sneha'],
            start_date=today - timedelta(days=7),
            end_date=today - timedelta(days=4),
            defaults={
                'status': 'returned',
                'message': "Needed for my capstone presentation! Will take great care.",
                'handover_confirmed_at': timezone.now() - timedelta(days=7),
                'return_confirmed_at': timezone.now() - timedelta(days=4)
            }
        )
        HandoverVerification.objects.get_or_create(
            borrow_request=br1,
            defaults={
                'pickup_verified_by_owner': True,
                'pickup_verified_by_borrower': True,
                'return_verified_by_owner': True,
                'return_verified_by_borrower': True
            }
        )
        BorrowPassport.objects.get_or_create(
            item=item_laptop,
            borrow_request=br1,
            event_type='return',
            defaults={
                'title': f"Returned by {users['sneha'].display_name}",
                'description': "Returned safely on-time in pristine condition.",
                'condition_at_event': 'like_new'
            }
        )
        Review.objects.get_or_create(
            borrow_request=br1,
            reviewer=users['sneha'],
            defaults={
                'reviewee': users['aryan'],
                'item': item_laptop,
                'rating': 5,
                'comment': "Aryan was super helpful and provided the charger and sleeve. The MacBook worked flawlessly!",
                'role': 'borrower_to_owner'
            }
        )

        # Transaction 2: Currently Active / In-Use (Camera borrowed by rohan from kartik)
        br2, _ = BorrowRequest.objects.get_or_create(
            item=item_camera,
            borrower=users['rohan'],
            start_date=today - timedelta(days=1),
            end_date=today + timedelta(days=2),
            defaults={
                'status': 'borrowed',
                'message': "Shooting a documentary for our campus film society.",
                'handover_confirmed_at': timezone.now() - timedelta(days=1)
            }
        )
        item_camera.is_available = False
        item_camera.save(update_fields=['is_available'])

        # Transaction 3: Accepted & Scheduled for Pickup (Drill borrowed by diya from rohan)
        br3, _ = BorrowRequest.objects.get_or_create(
            item=item_drill,
            borrower=users['diya'],
            start_date=today + timedelta(days=1),
            end_date=today + timedelta(days=3),
            defaults={
                'status': 'accepted',
                'message': "Assembling modular shelves in my hostel room."
            }
        )

        # Transaction 4: Pending Approval (Books requested by vikram from sneha)
        br4, _ = BorrowRequest.objects.get_or_create(
            item=item_books,
            borrower=users['vikram'],
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=5),
            defaults={
                'status': 'pending',
                'message': "Studying for the upcoming GATE mock exam series."
            }
        )

        # Transaction 5: Completed Return & Review (Badminton set borrowed by ananya from diya)
        br5, _ = BorrowRequest.objects.get_or_create(
            item=item_badminton,
            borrower=users['ananya'],
            start_date=today - timedelta(days=10),
            end_date=today - timedelta(days=8),
            defaults={
                'status': 'returned',
                'message': "Playing with hostel mates over the weekend.",
                'handover_confirmed_at': timezone.now() - timedelta(days=10),
                'return_confirmed_at': timezone.now() - timedelta(days=8)
            }
        )
        Review.objects.get_or_create(
            borrow_request=br5,
            reviewer=users['ananya'],
            defaults={
                'reviewee': users['diya'],
                'item': item_badminton,
                'rating': 5,
                'comment': "Rackets were well strung and very light. Great experience!",
                'role': 'borrower_to_owner'
            }
        )

        # 6. Sample Notifications
        Notification.objects.get_or_create(
            recipient=users['sneha'],
            sender=users['vikram'],
            title="New Borrow Request Received",
            defaults={
                'message': f"Vikram requested to borrow '{item_books.title}'.",
                'notification_type': 'request_new',
                'link_url': f"/borrowing/request/{br4.id}/"
            }
        )
        Notification.objects.get_or_create(
            recipient=users['rohan'],
            sender=users['kartik'],
            title="Return Due Tomorrow",
            defaults={
                'message': f"Friendly reminder: '{item_camera.title}' is due for return on {br2.end_date}.",
                'notification_type': 'return_reminder',
                'link_url': f"/borrowing/request/{br2.id}/"
            }
        )

        # Recalculate trust scores for all users
        for u in users.values():
            u.recalculate_trust_score()

        self.stdout.write(self.style.SUCCESS("✓ BorrowBuddy database successfully seeded with realistic peer data!"))
