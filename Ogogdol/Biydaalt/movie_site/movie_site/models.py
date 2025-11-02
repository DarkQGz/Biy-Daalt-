from neomodel import StructuredNode, StringProperty, IntegerProperty, RelationshipTo, RelationshipFrom

# ----- Movie Node -----
class Movie(StructuredNode):
    uid = IntegerProperty(unique_index=True)   # renamed from 'id'
    title = StringProperty(required=True)
    year = IntegerProperty()
    poster = StringProperty()  # path to poster image

    # Relationships
    actors = RelationshipTo('Person', 'ACTED_IN')
    directors = RelationshipTo('Person', 'DIRECTED')
    writers = RelationshipTo('Person', 'WROTE')
    producers = RelationshipTo('Person', 'PRODUCED')
    reviewed_by = RelationshipFrom('Person', 'REVIEWED')  # Person -> Movie via REVIEWED

# ----- Person Node -----
class Person(StructuredNode):
    uid = IntegerProperty(unique_index=True)  # renamed from 'id'
    name = StringProperty(required=True)
    birth_year = IntegerProperty()
    photo = StringProperty()  # path to image

    acted_in = RelationshipFrom('Movie', 'ACTED_IN')
    directed = RelationshipFrom('Movie', 'DIRECTED')
    wrote = RelationshipFrom('Movie', 'WROTE')
    produced = RelationshipFrom('Movie', 'PRODUCED')
    reviewed = RelationshipTo('Movie', 'REVIEWED')

# ----- Review Node -----
class Review(StructuredNode):
    rating = IntegerProperty()
    summary = StringProperty()
