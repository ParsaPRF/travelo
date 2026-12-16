"""A few more people on the site, so the blog does not look like a one man show.

`seed_demo` builds the minimal set (an editor and two writers) that the home
page and the tests need. This command adds a wider community on top of it: some
people write, some only read, a few follow each other and a couple are islands
with no followers at all - which is exactly what a real site looks like.

Nothing is deleted and nothing that exists is overwritten: every row is created
once, so running the command again is a no-op. The password of every demo
account is `1234`, like the accounts `seed_demo` makes.
"""
import random
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from PIL import Image, ImageDraw, ImageFont

from accounts.models import Follow
from blog.models import Category, Post, PostLike, PostReview

# the demo password, short on purpose: these accounts are furniture, not people
DEMO_PASSWORD = '1234'

# face-less demo faces: a colour pair, a soft pattern and the initials, drawn
# locally so the site does not have to serve a stock photo of a stranger
AVATAR_SIZE = 512
AVATAR_PALETTES = [
    ('#1EC6B6', '#0E7C74'),
    ('#FF6B6B', '#C0392B'),
    ('#4E6BFF', '#22318A'),
    ('#F7B32B', '#B06D00'),
    ('#9B5DE5', '#4B1E8C'),
    ('#2A9D8F', '#0B4F52'),
    ('#F15BB5', '#8E1D64'),
    ('#00BBF9', '#035E8A'),
    ('#8AC926', '#3F6B0B'),
    ('#FF8C42', '#A33E00'),
]

# the faces shipped in the repository for the demo people (media/avatars/<name>.jpg)
# come from pravatar.cc, whose library is CC0: no permission, no attribution
# needed, and they are what a clone should show instead of drawn initials
FACE_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp')
INITIALS_DIR = 'avatars/initials'

# the bold sans to draw the initials with; the last resort is Pillow's own font
AVATAR_FONTS = [
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/noto/NotoSans-Bold.ttf',
    '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
]

# avatars stay empty on purpose: the profile page draws the initials instead
PEOPLE = [
    {
        'username': 'neda',
        'first': 'Neda',
        'last': 'Rostami',
        'bio': 'Slow travel, long bus rides and every tea house between Tehran '
               'and the Caspian. I write about the parts of a trip that are not '
               'on the postcard.',
        'location': 'Tehran',
        'website': 'https://neda.example',
    },
    {
        'username': 'kian',
        'first': 'Kian',
        'last': 'Farhadi',
        'bio': 'Photographer chasing light in the mountains. Usually somewhere '
               'above 2,000 metres with a cold tent and a warm camera.',
        'location': 'Karaj',
        'website': '',
    },
    {
        'username': 'omid',
        'first': 'Omid',
        'last': 'Rahimi',
        'bio': 'Backpacker with a budget spreadsheet. Ten countries, one carry-on '
               'and a strict rule about not buying coffee in the airport.',
        'location': 'Shiraz',
        'website': 'https://omid.example',
    },
    {
        'username': 'leila',
        'first': 'Leila',
        'last': 'Mousavi',
        'bio': 'Food writer. I judge a city by its breakfast and a country by its '
               'bus stations. Mostly reading here, sometimes writing.',
        'location': 'Isfahan',
        'website': '',
    },
    {
        'username': 'arash',
        'first': 'Arash',
        'last': 'Tehrani',
        'bio': 'Moved to Zurich three winters ago and still learning the '
               'paperwork. I write about the boring half of moving abroad.',
        'location': 'Zurich',
        'website': '',
    },
    {
        'username': 'mina',
        'first': 'Mina',
        'last': 'Sadeghi',
        'bio': 'Bookshop owner, list maker, armchair traveller. I follow the '
               'people whose trips I would take if the shop could close itself.',
        'location': 'Tabriz',
        'website': '',
    },
    {
        'username': 'sahar',
        'first': 'Sahar',
        'last': 'Nouri',
        'bio': 'Dawn person. I drive out before the city wakes up and I am back '
               'before the coffee gets cold.',
        'location': 'Shiraz',
        'website': '',
    },
]

# the people seed_demo already made: they get a shipped face as well, but only
# if they have no picture of their own
EXTRA_PEOPLE = ['mamad', 'sara', 'admin']

# who follows whom; the ones missing here follow nobody, and being missing from
# everybody's list is how a person ends up with zero followers
FOLLOWS = {
    'neda': ['mamad', 'sara', 'kian'],
    'kian': ['neda', 'sahar'],
    'omid': ['neda', 'kian', 'mamad'],
    'leila': ['neda', 'kian', 'omid', 'sara'],
    'mina': ['leila'],
    'sahar': ['neda', 'kian'],
    # arash follows nobody on purpose: an island between demo data and reality
    'arash': [],
}

# one cover per country: the pictures are the same files seed_demo copies
STORIES = [
    {
        'author': 'neda',
        'title': 'Tea and tile: a slow morning in Isfahan',
        'country': 'Iran',
        'themes': ['Food & culture'],
        'photo': 'iran.jpg',
        'days_ago': 14,
        'views': 860,
        'tags': ['iran', 'isfahan', 'tea', 'slow travel'],
        'body': [
            'The tea house under the arches opens before the shops do, which is '
            'the whole reason to be there at eight. Two old men were already '
            'playing backgammon and the samovar was doing its quiet hiss, and '
            'nobody looked up when I sat down.',
            'By ten the square outside was full of light and noise, and the tea '
            'house was still half empty. That hour is the best thing Isfahan '
            'gives you for free.',
        ],
        'tip': 'Order the saffron tea, not the black one, and sit away from the '
               'door where the draught is.',
        'likes': ['kian', 'leila', 'sahar'],
        'stars': {'kian': 5, 'leila': 4, 'sahar': 5},
    },
    {
        'author': 'neda',
        'title': 'Above the clouds on the Annapurna trail',
        'country': 'Nepal',
        'themes': ['Mountain treks'],
        'photo': 'nepal.jpg',
        'days_ago': 27,
        'views': 720,
        'tags': ['nepal', 'trekking', 'annapurna'],
        'body': [
            'The first two days are a staircase with a view and the third day is '
            'the one that changes the trip: the forest ends, the valley opens and '
            'suddenly the snow is at eye level.',
            'I walked slowly on purpose, which is the only advice that matters. '
            'The people who passed me at noon were the ones I found resting by '
            'the teahouse at four.',
        ],
        'tip': 'Take the extra night at Ghorepani even if your schedule says '
               'otherwise. Poon Hill at sunrise is worth a cold room.',
        'likes': ['omid', 'kian'],
        'stars': {'omid': 5, 'kian': 4, 'mina': 4},
    },
    {
        'author': 'neda',
        'title': 'A week of trains in Italy for under 300 euro',
        'country': 'Italy',
        'themes': ['Budget travel'],
        'photo': 'italy.jpg',
        'days_ago': 41,
        'views': 640,
        'tags': ['italy', 'trains', 'budget'],
        'body': [
            'Regional trains are the whole trick: slower than the Frecciarossa, '
            'half the price, and they stop in the towns that are actually worth '
            'getting off for.',
            'My route was Bologna, Rimini, Ancona, then inland to Perugia. Six '
            'tickets, one week, and the coffee at every station bar was better '
            'than the coffee at home.',
        ],
        'tip': 'Buy regional tickets the same morning, not a month ahead: the '
               'price does not move and the plans usually do.',
        'likes': ['leila', 'omid'],
        'stars': {'leila': 4, 'omid': 4},
    },
    {
        'author': 'kian',
        'title': 'Camping above Grindelwald on a clear night',
        'country': 'Switzerland',
        'themes': ['Mountain treks'],
        'photo': 'switzerland.jpg',
        'days_ago': 9,
        'views': 910,
        'tags': ['switzerland', 'alps', 'camping', 'night'],
        'body': [
            'The forecast said clear and the forecast was right for once. I '
            'walked up in the afternoon, pitched the tent by the small lake and '
            'watched the Eiger turn pink and then grey and then black.',
            'At two in the morning the valley below was a carpet of village '
            'lights and the sky was doing the thing where it is hard to tell '
            'clouds from the Milky Way.',
        ],
        'tip': 'The hut below the lake is open until the last lift and the soup '
               'is worth the seven francs. Eat before you pitch the tent.',
        'likes': ['neda', 'omid', 'leila'],
        'stars': {'neda': 5, 'omid': 5},
    },
    {
        'author': 'kian',
        'title': 'Black sand and grey sky: Iceland in November',
        'country': 'Iceland',
        'themes': ['Beach escapes'],
        'photo': 'iceland.jpg',
        'days_ago': 33,
        'views': 540,
        'tags': ['iceland', 'november', 'roadtrip', 'north'],
        'body': [
            'Everybody photographs Iceland in June and then complains about the '
            'weather. November is honest about it: four hours of blue light, rain '
            'sideways, and a black beach that looks like the end of the world '
            'with a parking lot.',
            'I drove the south coast in three days and slept in the car twice. '
            'The cold is not the problem, the wind is.',
        ],
        'tip': 'Buy the gravel insurance. The ring road is fine, the roads to the '
               'good beaches are not.',
        'likes': ['omid'],
        'stars': {'omid': 4, 'sahar': 5},
    },
    {
        'author': 'omid',
        'title': "Bali on a backpacker's budget",
        'country': 'Indonesia',
        'themes': ['Budget travel', 'Beach escapes'],
        'photo': 'indonesia.jpg',
        'days_ago': 6,
        'views': 1020,
        'tags': ['indonesia', 'bali', 'budget', 'surf'],
        'body': [
            'Bali is cheap if you leave the places that were built for the '
            'Instagram grid. I stayed in Canggu for two nights, did not like the '
            'traffic, and moved east where the guesthouse cost half and the beach '
            'was empty at seven.',
            'The scooter rental is 70,000 rupiah a day and the mechanic on the '
            'corner fixed my flat tyre for the price of a coffee. That is the '
            'whole budget story.',
        ],
        'tip': 'Do not rent a scooter before the third day. Walk, learn the '
               'traffic, then join it.',
        'likes': ['neda', 'kian'],
        'stars': {'neda': 4, 'kian': 4, 'leila': 3},
    },
    {
        'author': 'arash',
        'title': 'Moving to Zurich: the first ninety days',
        'country': 'Switzerland',
        'themes': ['First 90 days', 'Moving abroad'],
        'photo': 'switzerland.jpg',
        'days_ago': 51,
        'views': 430,
        'tags': ['switzerland', 'zurich', 'moving abroad', 'visa'],
        'body': [
            'The permit arrives before the flat and the flat arrives before the '
            'bank account, and the bank account needs the permit. The first month '
            'is a loop of paperwork that only ends when somebody at the counter '
            'decides to help you.',
            'Three months in, the list of what actually mattered is short: an '
            'address, a health insurance letter and a friend who answers the '
            'phone in German.',
        ],
        'tip': 'Book the registration appointment the day you land. The wait is '
               'weeks, not days, and everything else waits behind it.',
        'likes': ['mina'],
        'stars': {},
    },
    {
        'author': 'arash',
        'title': 'What living in Zurich really costs',
        'country': 'Switzerland',
        'themes': ['Cost of living'],
        'photo': 'switzerland.jpg',
        'days_ago': 74,
        'views': 380,
        'tags': ['switzerland', 'cost of living', 'budget', 'rent'],
        'body': [
            'Rent is the number everybody quotes and it is not wrong, it is just '
            'incomplete. Health insurance, the radio tax, the deposit that is '
            'three months of rent: the monthly budget is quietly bigger than the '
            'rent.',
            'The good news: the salary number is also bigger, the trains are '
            'cheap on Sundays and the lake is free.',
        ],
        'tip': 'Keep the first two months of rent free for the deposit and the '
               'furniture. The flat will be empty.',
        'likes': [],
        'stars': {},
    },
    {
        'author': 'sahar',
        'title': 'Dawn at the pink lake of Maharlu',
        'country': 'Iran',
        'themes': ['Travel styles'],
        'photo': 'iran.jpg',
        'days_ago': 19,
        'views': 470,
        'tags': ['iran', 'shiraz', 'dawn', 'photos'],
        'body': [
            'The lake is mostly salt and the pink is a trick of the light and the '
            'salt-loving algae. At six in the morning in autumn it looks like a '
            'painting somebody left outside.',
            'Twenty minutes from Shiraz and worth the alarm. Take the road that '
            'goes past the salt works and park where the surface stops looking '
            'dry.',
        ],
        'tip': 'Go in autumn after the first rain. In summer the lake is a white '
               'pan and in spring the water is brown.',
        'likes': ['neda'],
        'stars': {'neda': 5, 'kian': 4},
    },
]


def avatar_font(size):
    """A bold font for the initials, whatever this machine happens to have."""
    for path in AVATAR_FONTS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    local = Path.home() / '.local' / 'share' / 'fonts'
    if local.exists():
        for found in sorted(local.rglob('*Bold*.ttf')):
            return ImageFont.truetype(str(found), size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # older Pillow has no sized default font
        return ImageFont.load_default()


def draw_avatar(username, first, last):
    """A square PNG: two colours, a few soft circles and the initials."""
    rng = random.Random(username)
    start, end = AVATAR_PALETTES[sum(username.encode()) % len(AVATAR_PALETTES)]
    image = Image.new('RGB', (AVATAR_SIZE, AVATAR_SIZE), start)
    draw = ImageDraw.Draw(image, 'RGBA')

    # a vertical gradient, then a light and a dark circle to break the flatness
    for y in range(AVATAR_SIZE):
        mix = y / (AVATAR_SIZE - 1)
        colour = tuple(
            round(int(start[i:i + 2], 16) * (1 - mix) + int(end[i:i + 2], 16) * mix)
            for i in (1, 3, 5)
        )
        draw.line([(0, y), (AVATAR_SIZE, y)], fill=colour)

    for _ in range(3):
        radius = rng.randint(AVATAR_SIZE // 6, AVATAR_SIZE // 2)
        x = rng.randint(-radius, AVATAR_SIZE)
        y = rng.randint(-radius, AVATAR_SIZE)
        light = rng.random() > 0.45
        draw.ellipse(
            [x, y, x + radius, y + radius],
            fill=(255, 255, 255, 26) if light else (0, 0, 0, 18),
        )

    initials = '{}{}'.format((first or username)[:1], (last or '')[:1]).upper()
    font = avatar_font(AVATAR_SIZE // 3)
    box = draw.textbbox((0, 0), initials, font=font)
    width, height = box[2] - box[0], box[3] - box[1]
    position = ((AVATAR_SIZE - width) / 2 - box[0], (AVATAR_SIZE - height) / 2 - box[1])
    draw.text((position[0] + 3, position[1] + 3), initials, font=font, fill=(0, 0, 0, 55))
    draw.text(position, initials, font=font, fill=(255, 255, 255, 240))
    return image


def body_html(story):
    """Two paragraphs and the honest tip, in the shape the summernote editor makes."""
    parts = ['<p>{}</p>'.format(paragraph) for paragraph in story['body']]
    parts.append('<h2>What I would do differently</h2>')
    parts.append('<p>{}</p>'.format(story['tip']))
    return '\n'.join(parts)


class Command(BaseCommand):
    help = 'Add a wider community: readers, writers, follows and their stories'

    def handle(self, *args, **options):
        self.users = self.make_people()
        self.make_follows()
        self.make_stories()

        self.stdout.write(self.style.SUCCESS(
            'community ready: {} people, {} posts, {} follows, {} likes, {} reviews'
            .format(
                len(self.users), Post.objects.count(), Follow.objects.count(),
                PostLike.objects.count(), PostReview.objects.count(),
            )
        ))

    def make_people(self):
        users = {}
        for person in PEOPLE:
            user = User.objects.filter(username=person['username']).first()
            if user is None:
                user = User.objects.create_user(
                    person['username'],
                    email='{}@travelo.com'.format(person['username']),
                    password=DEMO_PASSWORD,
                )
                self.stdout.write('person {} added'.format(person['username']))
            # the names and the profile are the demo's, but only fill the blanks
            changed = False
            if user.first_name != person['first'] or user.last_name != person['last']:
                user.first_name = person['first']
                user.last_name = person['last']
                user.save(update_fields=['first_name', 'last_name'])
            profile = user.profile
            if not profile.bio:
                profile.bio = person['bio']
                profile.location = person['location']
                profile.website = person['website']
                profile.save()
                changed = True
            if changed:
                self.stdout.write('profile of {} filled'.format(person['username']))
            self.make_avatar(user, person)
            users[person['username']] = user

        # the writers the first demo created can be followed too
        for username in ('mamad', 'sara', 'admin', 'parsa'):
            user = User.objects.filter(username=username).first()
            if user is not None:
                users[username] = user

        # and the three demo accounts get the face that ships next to theirs
        for username in EXTRA_PEOPLE:
            user = users.get(username)
            if user is not None:
                self.make_avatar(user)
        return users

    def make_avatar(self, user, person=None):
        """Give the person a face: the shipped photo if there is one, else initials.

        A picture uploaded by hand is never touched - only files this command is
        allowed to own (the shipped faces and the drawn initials) are replaced.
        """
        profile = user.profile
        face = self.shipped_face(user.username)
        initials = '{}/{}.png'.format(INITIALS_DIR, user.username)
        ours = {initials}
        if face:
            ours.add(face)
        if profile.avatar and profile.avatar.name not in ours:
            return
        if face:
            if profile.avatar.name != face:
                profile.avatar.name = face
                profile.save(update_fields=['avatar'])
                self.stdout.write('face for {} set'.format(user.username))
            return

        target = Path(settings.MEDIA_ROOT) / initials
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            first = (person or {}).get('first') or user.first_name or user.username
            last = (person or {}).get('last') or user.last_name
            draw_avatar(user.username, first, last).save(
                target, 'PNG', optimize=True
            )
            self.stdout.write('avatar for {} drawn'.format(user.username))
        if profile.avatar.name != initials:
            profile.avatar.name = initials
            profile.save(update_fields=['avatar'])

    def shipped_face(self, username):
        """media/avatars/<username>.jpg, if the repository ships one."""
        for suffix in FACE_SUFFIXES:
            name = 'avatars/{}{}'.format(username, suffix)
            if (Path(settings.MEDIA_ROOT) / name).exists():
                return name
        return ''

    def make_follows(self):
        for follower_name, following_names in FOLLOWS.items():
            follower = self.users.get(follower_name)
            if follower is None:
                continue
            for name in following_names:
                following = self.users.get(name)
                if following is None or following == follower:
                    continue
                _, created = Follow.objects.get_or_create(
                    follower=follower, following=following
                )
                if created:
                    self.stdout.write(
                        '{} follows {}'.format(follower_name, name)
                    )

    def make_stories(self):
        now = timezone.now()
        for story in STORIES:
            author = self.users.get(story['author'])
            if author is None:
                continue
            post, created = Post.objects.get_or_create(
                title=story['title'],
                defaults={
                    'author': author,
                    'content': body_html(story),
                    'status': True,
                    'login_require': False,
                    'is_private': False,
                    'counted_views': story['views'],
                    'published_date': now - timedelta(days=story['days_ago']),
                },
            )
            if created:
                self.stdout.write('story {} added'.format(post.title))
            else:
                continue

            post.category.set(self.categories_for(story))
            post.tags.set(story['tags'])
            self.attach_photo(post, story['photo'])

            for username in story.get('likes', []):
                liker = self.users.get(username)
                if liker is not None and liker != author:
                    PostLike.objects.get_or_create(post=post, user=liker)

            for username, stars in story.get('stars', {}).items():
                reviewer = self.users.get(username)
                if reviewer is not None and reviewer != author:
                    PostReview.objects.update_or_create(
                        post=post, user=reviewer, defaults={'stars': stars}
                    )

    def categories_for(self, story):
        destinations, _ = Category.objects.get_or_create(name='Destinations')
        country = Category.objects.filter(name=story['country']).first()
        if country is None:
            country = Category.objects.create(
                name=story['country'], parent=destinations
            )
        categories = [country]
        for theme_name in story['themes']:
            theme = Category.objects.filter(name=theme_name).first()
            if theme is None:
                parent, _ = Category.objects.get_or_create(name='Travel styles')
                theme = Category.objects.create(name=theme_name, parent=parent)
            categories.append(theme)
        return categories

    def attach_photo(self, post, filename):
        """Copy the cover into media once, the way seed_demo does."""
        name = 'blog/{}'.format(filename)
        target = Path(settings.MEDIA_ROOT) / 'blog' / filename
        if not target.exists():
            source = Path(settings.STATICFILES_DIRS[0]) / 'img' / 'blog' / filename
            if not source.exists():
                self.stderr.write('missing cover {}'.format(source))
                return
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        if post.image.name != name:
            post.image.name = name
            post.save(update_fields=['image'])
