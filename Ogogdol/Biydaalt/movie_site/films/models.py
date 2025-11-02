from neomodel import StructuredNode, StringProperty, IntegerProperty

class Movie(StructuredNode):
    title = StringProperty(unique_index=True, required=True)
    year = IntegerProperty()
