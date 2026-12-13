from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from blog.models import Category, Comment, Post
from website.models import Newsletter, Testimonial

# cover pictures, copied from static into media when the posts are created
PHOTO_DIR = Path(settings.STATICFILES_DIRS[0]) / 'img' / 'blog'

# one post per destination, that is enough for the home page and the blog list
POSTS = [
    {
        'title': 'Five days in Cinque Terre',
        'category': 'Italy',
        'photo': 'italy.jpg',
        'author': 'mamad',
        'days_ago': 12,
        'views': 1240,
        'tags': ['italy', 'hiking', 'coast'],
        'body': [
            'The villages of Cinque Terre are glued to the cliffs, so every walk '
            'starts or ends with stairs. I took the train on the first day and did '
            'the coastal path between Manarola and Corniglia on the second, which is '
            'the easy one and still has the best view of the whole trip.',
            'Manarola at sunset is exactly what the postcards promise, but the '
            'quiet part is the morning. Before nine the harbour belongs to the '
            'fishermen and to whoever is awake enough to walk down there.',
        ],
        'tip': 'Buy the Cinque Terre Card only if you plan to use the trails, the '
               'train ticket alone is cheaper for two villages.',
    },
    {
        'title': 'Rio from above: Sugarloaf and the bay',
        'category': 'Brazil',
        'photo': 'brazil.jpg',
        'author': 'sara',
        'days_ago': 20,
        'views': 980,
        'tags': ['brazil', 'rio', 'viewpoint'],
        'body': [
            'Everybody tells you to go up Sugarloaf in the morning, they are right. '
            'The cable car is packed by eleven and the clouds usually roll in after '
            'lunch.',
            'From the top the whole bay fits into one picture: Botafogo on the left, '
            'Copacabana on the right and the Christ statue somewhere in the haze in '
            'the middle.',
        ],
        'tip': 'The second cable car stop (Urca) has a short trail with almost the '
               'same view for free.',
    },
    {
        'title': 'Walking the Golden Gate Bridge at sunrise',
        'category': 'America',
        'photo': 'america.jpg',
        'author': 'mamad',
        'days_ago': 5,
        'views': 1530,
        'tags': ['usa', 'california', 'sunrise'],
        'body': [
            'The bridge is 2.7 km from end to end, which sounds short until the wind '
            'hits you in the middle. I started from the San Francisco side at 6:30 '
            'and made it across in about forty minutes with a lot of stopping.',
            'The fog was still sitting on the towers when I started and it lifted '
            'just as the first ferries went under, so the photos from the second half '
            'are the good ones.',
        ],
        'tip': 'Ride the bus back from Sausalito instead of walking the bridge twice, '
               'your legs will thank you.',
    },
    {
        'title': 'Gokyo Ri, the best view of Everest',
        'category': 'Nepal',
        'photo': 'nepal.jpg',
        'author': 'sara',
        'days_ago': 28,
        'views': 870,
        'tags': ['nepal', 'himalaya', 'trekking'],
        'body': [
            'Gokyo Ri is 5,357 m and it takes about two hours from the village if '
            'you go slow, which you should. I left at four in the morning with a '
            'headlamp and reached the top half an hour before the sun.',
            'From the summit you get four of the eight-thousanders in one frame: '
            'Everest, Lhotse, Makalu and Cho Oyu. The lakes below are frozen for most '
            'of the season and that turquoise colour is real.',
        ],
        'tip': 'Sleep one extra night in Gokyo before the climb, the altitude is no '
               'joke and the view is not going anywhere.',
    },
    {
        'title': 'A week in a Maldives water villa',
        'category': 'Maldives',
        'photo': 'maldives.jpg',
        'author': 'admin',
        'days_ago': 15,
        'views': 1120,
        'tags': ['maldives', 'beach', 'snorkeling'],
        'body': [
            'A water villa sounds like a marketing thing until you wake up and the '
            'floor under your feet is the lagoon. The reef starts about ten metres '
            'from the ladder so I did not use the pool the whole week.',
            'The atoll is small enough to walk around in an hour. Food comes twice a '
            'day by boat, and after eight in the evening the island is completely '
            'quiet except for the water.',
        ],
        'tip': 'Take your own mask and fins if you can, the rented ones are fine but '
               'they never fit properly.',
    },
    {
        'title': 'Sunset at Tanah Lot',
        'category': 'Indonesia',
        'photo': 'indonesia.jpg',
        'author': 'mamad',
        'days_ago': 34,
        'views': 1050,
        'tags': ['indonesia', 'bali', 'temple'],
        'body': [
            'Tanah Lot sits on a rock that turns into an island when the tide comes '
            'in, so the whole thing changes twice a day. I got there at five, which '
            'was already late for a good spot.',
            'The temple itself is small and you cannot go inside, the show is the '
            'rock and the waves and the sun going down behind it.',
        ],
        'tip': 'Stay after the sunset, the crowd leaves in fifteen minutes and the '
               'place gets a completely different mood.',
    },
    {
        'title': 'Camping under the Matterhorn',
        'category': 'Switzerland',
        'photo': 'switzerland.jpg',
        'author': 'sara',
        'days_ago': 42,
        'views': 760,
        'tags': ['switzerland', 'alps', 'camping'],
        'body': [
            'We took the cable car up to Schwarzsee and walked from there, which '
            'saves about six hundred metres of climbing and most of your patience.',
            'The mountain shows up from the tent door at six in the morning, pink '
            'for about four minutes and then plain white for the rest of the day.',
        ],
        'tip': 'The refuge at Schwarzsee is warm and cheap compared to Zermatt, and '
               'they let you refill water for free.',
    },
    {
        'title': 'Chasing waterfalls on the south coast of Iceland',
        'category': 'Iceland',
        'photo': 'iceland.jpg',
        'author': 'mamad',
        'days_ago': 50,
        'views': 530,
        'tags': ['iceland', 'waterfall', 'roadtrip'],
        'body': [
            'The south coast is basically one road with waterfalls every ten '
            'minutes, so a trip that looks like three stops on the map turns into a '
            'full day. Seljalandsfoss is the one you can walk behind, bring a jacket '
            'that does not mind getting wet.',
            'We stopped at Skogafoss on the second day and climbed the stairs on the '
            'right side, which is a few hundred steps and worth every one of them.',
        ],
        'tip': 'Fill the tank whenever you pass a station, the east part of the road '
               'has long empty stretches.',
    },
    {
        'title': 'Sydney in three days',
        'category': 'Australia',
        'photo': 'australia.jpg',
        'author': 'admin',
        'days_ago': 58,
        'views': 410,
        'tags': ['australia', 'sydney', 'citybreak'],
        'body': [
            'Three days is short for Sydney but enough for the harbour, the opera '
            'house and one beach. The ferry to Manly is the cheapest harbour cruise '
            'you will ever take.',
            'The Botanic Garden walk from the opera house to Mrs Macquaries Point is '
            'about half an hour and gives you the postcard angle of both the bridge '
            'and the opera house in one photo.',
        ],
        'tip': 'Use the Opal card for everything, single paper tickets cost about '
               'double.',
    },
    {
        'title': 'Isfahan, the bridge with thirty-three arches',
        'category': 'Iran',
        'photo': 'iran.jpg',
        'author': 'mamad',
        'days_ago': 8,
        'views': 890,
        'tags': ['iran', 'isfahan', 'architecture'],
        'body': [
            'Si-o-se Pol is the bridge everybody photographs, but the arches are only '
            'the bottom half: the upper level is a covered walkway where half the '
            'city sits in the shade in the afternoon, and nobody is in a hurry to '
            'leave.',
            'The Zayandeh Rud has been dry for years, so you can walk the riverbed '
            'instead of the deck, and that is the view that shows how long the '
            'bridge really is. Naqsh-e Jahan square is the other half of the trip: '
            'the Sheikh Lotfollah dome goes from cream to pink as the sun moves, and '
            'the locals come out with picnic blankets in the late afternoon.',
        ],
        'tip': 'Come back to the bridge after dark, the arches light up and the dry '
               'riverbed fills with tea and conversations.',
    },
]

COMMENTS = [
    ('Nina', 'nina@example.com', 'Five days in Cinque Terre',
     'The morning tip is so true, we had the harbour almost to ourselves.'),
    ('Reza', 'reza@example.com', 'Walking the Golden Gate Bridge at sunrise',
     'Did the same walk last spring, the wind in the middle is unreal.'),
    ('Dana', 'dana@example.com', 'A week in a Maldives water villa',
     'How was the food on the island? Thinking about booking the same atoll.'),
    ('Tom', 'tom@example.com', 'Gokyo Ri, the best view of Everest',
     'Great write up. Did you take anything for the altitude?'),
]


def body_html(post):
    # build the post body out of the paragraphs plus a highlighted tip at the end
    parts = ['<p>{}</p>'.format(paragraph) for paragraph in post['body']]
    parts.append('<h2>What I would do differently</h2>')
    parts.append('<p>{}</p>'.format(post['tip']))
    return '\n'.join(parts)


class Command(BaseCommand):
    help = 'Fill the database with demo users, posts and comments for the site'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Delete the existing blog posts and comments before seeding',
        )

    def handle(self, *args, **options):
        if options['reset']:
            Comment.objects.all().delete()
            Post.objects.all().delete()
            self.stdout.write('cleared the old demo posts')

        self.make_users()
        categories = self.make_categories()
        self.make_posts(categories)
        self.make_comments()
        self.make_newsletter()
        self.make_testimonials()

        self.stdout.write(self.style.SUCCESS(
            'seed done: {} posts, {} categories'.format(
                Post.objects.count(), Category.objects.count())
        ))

    def make_users(self):
        people = [
            ('admin', 'Admin', 'Travelo', True),
            ('mamad', 'Mohammad', 'Ahmadi', False),
            ('sara', 'Sara', 'Karimi', False),
        ]
        for username, first, last, is_admin in people:
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={'email': '{}@travelo.com'.format(username)},
            )
            user.first_name = first
            user.last_name = last
            user.is_staff = is_admin
            user.is_superuser = is_admin
            # the demo password is short on purpose, this is not a real site
            user.set_password('1234')
            user.save()
            self.stdout.write('user {} ready'.format(username))

    def make_categories(self):
        """The theme tree the dashboard groups its checkboxes by."""
        themes = {
            'Destinations': [],
            'Moving abroad': [
                'Visas & residency', 'Cost of living', 'First 90 days',
                'Moving with family',
            ],
            'Study & work': ['Study abroad', 'Work abroad', 'Remote work'],
            'Travel styles': [
                'City breaks', 'Beach escapes', 'Mountain treks',
                'Food & culture', 'Budget travel',
            ],
        }
        parents = {}
        for name, children in themes.items():
            parents[name], _ = Category.objects.get_or_create(name=name, parent=None)
            for child in children:
                Category.objects.get_or_create(name=child, parent=parents[name])

        categories = {}
        for post in POSTS:
            name = post['category']
            if name not in categories:
                # every story in the demo is about a place
                categories[name], _ = Category.objects.get_or_create(
                    name=name, defaults={'parent': parents['Destinations']},
                )
        return categories

    def make_posts(self, categories):
        now = timezone.now()
        for spec in POSTS:
            author = User.objects.filter(username=spec['author']).first()
            post, _ = Post.objects.update_or_create(
                title=spec['title'],
                defaults={
                    'author': author,
                    'content': body_html(spec),
                    'status': True,
                    'login_require': False,
                    'counted_views': spec['views'],
                    'published_date': now - timedelta(days=spec['days_ago']),
                },
            )
            post.category.set([categories[spec['category']]])
            post.tags.set(spec['tags'])
            self.attach_photo(post, spec['photo'])
            self.stdout.write('post {} ready'.format(post.title))

    def attach_photo(self, post, filename):
        # copy once into media, rerunning should not duplicate it
        source = PHOTO_DIR / filename
        if not source.exists():
            self.stderr.write('missing photo {}'.format(source))
            return

        media_root = Path(settings.MEDIA_ROOT)
        target_dir = media_root / 'blog'
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / filename
        if not target.exists():
            target.write_bytes(source.read_bytes())

        name = 'blog/{}'.format(filename)
        if post.image.name != name:
            post.image.name = name
            post.save(update_fields=['image'])

    def make_comments(self):
        for name, email, title, message in COMMENTS:
            post = Post.objects.filter(title=title).first()
            if post is None:
                continue
            Comment.objects.update_or_create(
                post=post,
                name=name,
                defaults={
                    'email': email,
                    'subject': 'Question about the trip',
                    'message': message,
                    'approved': True,
                },
            )

    def make_testimonials(self):
        """The quotes the home page carousel used to hardcode, for real demo accounts."""
        quotes = {
            'sara': (
                "Three days in Rome and I still think about the tiny pasta place "
                "near Campo de' Fiori. The itinerary here matched what we found "
                "on the ground."
            ),
            'mamad': (
                'I used the Bali guide for a solo trip and it saved me a lot of '
                'guessing. The beach notes were honest about the crowds, which I '
                'appreciated.'
            ),
        }
        for username, quote in quotes.items():
            user = User.objects.filter(username=username).first()
            if user is None:
                continue
            # get_or_create, so a quote an editor changed is not overwritten
            Testimonial.objects.get_or_create(
                author=user,
                defaults={'quote': quote, 'is_published': True},
            )

    def make_newsletter(self):
        for email in ['nina@example.com', 'reza@example.com']:
            Newsletter.objects.get_or_create(email=email)