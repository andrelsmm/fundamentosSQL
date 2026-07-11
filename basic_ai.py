"""
Basic AI example: a perceptron that learns the AND logic gate.

A perceptron is one of the simplest forms of a neural network: it takes
weighted inputs, sums them, and passes the result through an activation
function to produce an output. Over many training iterations it adjusts
its weights based on its errors, gradually "learning" the pattern.

Run it directly:
    python basic_ai.py
"""

import random


class Perceptron:
    def __init__(self, num_inputs, learning_rate=0.1):
        self.weights = [random.uniform(-1, 1) for _ in range(num_inputs)]
        self.bias = random.uniform(-1, 1)
        self.learning_rate = learning_rate

    def activate(self, x):
        return 1 if x >= 0 else 0

    def predict(self, inputs):
        total = sum(w * i for w, i in zip(self.weights, inputs)) + self.bias
        return self.activate(total)

    def train(self, training_data, epochs=100):
        for _ in range(epochs):
            for inputs, target in training_data:
                prediction = self.predict(inputs)
                error = target - prediction
                for i in range(len(self.weights)):
                    self.weights[i] += self.learning_rate * error * inputs[i]
                self.bias += self.learning_rate * error


def main():
    # Training data for the AND logic gate: (inputs, expected_output)
    training_data = [
        ([0, 0], 0),
        ([0, 1], 0),
        ([1, 0], 0),
        ([1, 1], 1),
    ]

    ai = Perceptron(num_inputs=2)
    ai.train(training_data, epochs=100)

    print("Basic AI - Perceptron trained on the AND gate")
    for inputs, expected in training_data:
        prediction = ai.predict(inputs)
        print(f"Input: {inputs} -> Prediction: {prediction} (expected: {expected})")


if __name__ == "__main__":
    main()
