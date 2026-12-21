# 类（class)

# 一 ，定义

```c++
// C++ 风格：数据 + 行为绑定在一起
class Point {
private:
    double x;
    double y;

public:
    void set(double new_x, double new_y)
    {
        x = new_x;
        y = new_y;
    }

    double distance_to(const Point& other) const
    {
        double dx = x - other.x;
        double dy = y - other.y;
        return std::sqrt(dx * dx + dy * dy);
    }

    void print() const
    {
        std::cout << "(" << x << ", " << y << ")";
    }
};
//调用示例，没有加static均需实例化后才可以调用
P1.set(1,2);
P2.set(4,6);
double distance;
distance = P1.distance_to(P2);
```

## 成员函数定义方式

### 类体内定义

```c++
class Point {
private:
    double x;
    double y;

public:
    double get_x() const { return x; }
    double get_y() const { return y; }
};
```

### 类体外定义——作用域解析运算符

> hpp本质上还是cpp的头文件，区别在于不可使用namespace std,
>
> 一般来说，*.h里面只有声明，没有实现，而*.hpp里声明实现都有，后者可以减少.cpp的数量。
>
> [h、cpp和hpp头文件之间使用区别-CSDN博客](https://blog.csdn.net/zhoumoon/article/details/106330506)