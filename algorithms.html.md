# Algorithms

Import these from `proxyproviders.algorithms` and pass one to `get_proxy()`. See [Choosing a proxy](https://davidteather.github.io/proxyproviders/choosing-a-proxy.html.md).

<a id="module-proxyproviders.algorithms"></a>

Selection algorithms for choosing proxies from a provider.

<a id="proxyproviders.algorithms.Algorithm"></a>

### *class* Algorithm

Bases: `ABC`

Base class for proxy selection algorithms.

Users can extend this class to create custom proxy selection logic.

### Example

```pycon
>>> class MyAlgorithm(Algorithm):
...     def select(self, proxies):
...         return proxies[0]  # Always return first proxy
...
>>> algorithm = MyAlgorithm()
>>> proxy = provider.get_proxy(algorithm)
```

<a id="proxyproviders.algorithms.Algorithm.select"></a>

#### *abstractmethod* select(proxies: List[[Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)]) → [Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)

Select a proxy from the list.

* **Parameters:**
  **proxies** -- List of available proxies
* **Returns:**
  Selected proxy
* **Raises:**
  **ValueError** -- If proxy list is empty

<a id="proxyproviders.algorithms.Random"></a>

### *class* Random

Bases: [`Algorithm`](#proxyproviders.algorithms.Algorithm)

Random proxy selection algorithm.

Selects a random proxy from the available list on each call.

### Example

```pycon
>>> algorithm = Random()
>>> proxy = provider.get_proxy(algorithm)
```

<a id="proxyproviders.algorithms.Random.select"></a>

#### select(proxies: List[[Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)]) → [Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)

Select a random proxy from the list.

* **Parameters:**
  **proxies** -- List of available proxies
* **Returns:**
  Randomly selected proxy
* **Raises:**
  **ValueError** -- If proxy list is empty

<a id="proxyproviders.algorithms.RoundRobin"></a>

### *class* RoundRobin

Bases: [`Algorithm`](#proxyproviders.algorithms.Algorithm)

Round-robin proxy selection algorithm with state tracking.

Cycles through proxies in order, maintaining state across calls.
Each RoundRobin instance maintains its own independent state.

### Example

```pycon
>>> algorithm = RoundRobin()
>>> proxy1 = provider.get_proxy(algorithm)
>>> proxy2 = provider.get_proxy(algorithm)  # Next proxy in sequence
```

<a id="proxyproviders.algorithms.RoundRobin.select"></a>

#### select(proxies: List[[Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)]) → [Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)

Select next proxy in round-robin sequence.

* **Parameters:**
  **proxies** -- List of available proxies
* **Returns:**
  Next proxy in round-robin sequence
* **Raises:**
  **ValueError** -- If proxy list is empty

<a id="proxyproviders.algorithms.First"></a>

### *class* First

Bases: [`Algorithm`](#proxyproviders.algorithms.Algorithm)

First proxy selection algorithm.

Always selects the first proxy from the list.
Useful for deterministic behavior or when proxies are pre-sorted.

### Example

```pycon
>>> algorithm = First()
>>> proxy = provider.get_proxy(algorithm)  # Always first proxy
```

<a id="proxyproviders.algorithms.First.select"></a>

#### select(proxies: List[[Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)]) → [Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)

Select the first proxy from the list.

* **Parameters:**
  **proxies** -- List of available proxies
* **Returns:**
  First proxy in the list
* **Raises:**
  **ValueError** -- If proxy list is empty
