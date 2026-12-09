class base_gate():
    def __init__(self, name):
        self.name = name
        self.inputs = []
        self.output = None

    def add_input(self, input_gate):
        self.inputs.append(input_gate)

    def set_output(self, output_gate):
        self.output = output_gate

    def evaluate(self):
        raise NotImplementedError("Subclasses should implement this method.")
