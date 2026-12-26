class Problem(Exception):
    # the text is shown to the user
    def __init__(self, text, status=400):
        super().__init__(text)
        self.status = status
